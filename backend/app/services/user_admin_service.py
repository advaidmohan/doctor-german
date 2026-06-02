from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import User, UserPlan, UserRole
from app.models.schemas import AdminCreateUserRequest, UserAdminOut
from app.services.auth_service import hash_password


def user_to_admin_out(user: User) -> UserAdminOut:
    return UserAdminOut(
        id=user.id,
        email=user.email,
        username=user.username,
        role=user.role.value,
        plan=user.plan.value,
        is_active=user.is_active,
        is_approved=user.is_approved,
        created_at=user.created_at.isoformat() if user.created_at else "",
    )


def create_user(db: Session, body: AdminCreateUserRequest) -> UserAdminOut:
    email = body.email.strip().lower()
    username = body.username.strip()
    role = UserRole(body.role)
    plan = UserPlan.pro if role == UserRole.admin else UserPlan(body.plan)

    existing = db.scalar(
        select(User).where((User.email == email) | (User.username == username))
    )
    if existing:
        if existing.email == email:
            raise HTTPException(status_code=409, detail="Email already registered")
        raise HTTPException(status_code=409, detail="Username already taken")

    user = User(
        email=email,
        username=username,
        password_hash=hash_password(body.password),
        role=role,
        plan=plan,
        is_active=True,
        is_approved=body.is_approved if role != UserRole.admin else True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user_to_admin_out(user)


def list_users(db: Session) -> list[UserAdminOut]:
    rows = db.scalars(select(User).order_by(User.created_at.desc())).all()
    return [user_to_admin_out(u) for u in rows]


def _get_users_by_ids(db: Session, user_ids: list[str]) -> list[User]:
    if not user_ids:
        return []
    rows = db.scalars(select(User).where(User.id.in_(user_ids))).all()
    found = {u.id: u for u in rows}
    missing = [uid for uid in user_ids if uid not in found]
    if missing:
        raise HTTPException(status_code=404, detail="One or more users not found")
    return [found[uid] for uid in user_ids]


def approve_users(db: Session, user_ids: list[str]) -> int:
    users = _get_users_by_ids(db, user_ids)
    count = 0
    for user in users:
        if user.role == UserRole.admin:
            continue
        user.is_approved = True
        user.is_active = True
        count += 1
    db.commit()
    return count


def revoke_users(db: Session, user_ids: list[str]) -> int:
    users = _get_users_by_ids(db, user_ids)
    count = 0
    for user in users:
        if user.role == UserRole.admin:
            continue
        user.is_approved = False
        count += 1
    db.commit()
    return count


def _admin_count(db: Session) -> int:
    return int(
        db.scalar(
            select(func.count()).select_from(User).where(User.role == UserRole.admin)
        )
        or 0
    )


def set_user_role(db: Session, user_id: str, role: UserRole) -> UserAdminOut:
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    if user.role == role:
        return user_to_admin_out(user)

    if role == UserRole.admin:
        user.role = UserRole.admin
        user.plan = UserPlan.pro
        user.is_approved = True
        user.is_active = True
    else:
        if user.role == UserRole.admin and _admin_count(db) <= 1:
            raise HTTPException(
                status_code=400,
                detail="Cannot demote the last admin account",
            )
        user.role = UserRole.user

    db.commit()
    db.refresh(user)
    return user_to_admin_out(user)


def set_user_plan(db: Session, user_id: str, plan: UserPlan) -> UserAdminOut:
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    if user.role == UserRole.admin:
        plan = UserPlan.pro

    if user.plan != plan:
        user.plan = plan
        db.commit()
        db.refresh(user)

    return user_to_admin_out(user)
