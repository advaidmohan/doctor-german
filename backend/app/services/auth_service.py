from datetime import datetime, timedelta, timezone

import bcrypt
from jose import JWTError, jwt
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config.settings import settings
from app.db.models import User, UserPlan, UserRole
from app.models.schemas import UserOut


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(plain: str, hashed: str) -> bool:
    return bcrypt.checkpw(plain.encode("utf-8"), hashed.encode("utf-8"))


def create_access_token(user_id: str, role: UserRole) -> str:
    expire = datetime.now(timezone.utc) + timedelta(
        minutes=settings.jwt_expire_minutes
    )
    payload = {
        "sub": user_id,
        "role": role.value,
        "exp": expire,
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def decode_token(token: str) -> dict | None:
    try:
        return jwt.decode(
            token, settings.jwt_secret, algorithms=[settings.jwt_algorithm]
        )
    except JWTError:
        return None


def can_user_login(user: User) -> str | None:
    """Return an error message if login should be denied, else None."""
    if not user.is_active:
        return "This account has been disabled."
    if user.role != UserRole.admin and not user.is_approved:
        return "Your account is waiting for admin approval."
    return None


def authenticate_user(db: Session, email: str, password: str) -> tuple[User | None, str | None]:
    user = db.scalar(select(User).where(User.email == email.strip().lower()))
    if not user or not verify_password(password, user.password_hash):
        return None, None
    login_error = can_user_login(user)
    if login_error:
        return user, login_error
    return user, None


def get_user_by_id(db: Session, user_id: str) -> User | None:
    return db.get(User, user_id)


def register_user(
    db: Session,
    email: str,
    username: str,
    password: str,
    role: UserRole = UserRole.user,
) -> User:
    email_norm = email.strip().lower()
    username_norm = username.strip()
    existing = db.scalar(
        select(User).where((User.email == email_norm) | (User.username == username_norm))
    )
    if existing:
        if existing.email == email_norm:
            raise ValueError("Email already registered")
        raise ValueError("Username already taken")

    user = User(
        email=email_norm,
        username=username_norm,
        password_hash=hash_password(password),
        role=role,
        is_active=True,
        is_approved=role == UserRole.admin,
        plan=UserPlan.pro if role == UserRole.admin else UserPlan.free,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def user_to_out(user: User) -> UserOut:
    return UserOut(
        id=user.id,
        email=user.email,
        username=user.username,
        role=user.role.value,
        is_approved=user.is_approved,
        plan=user.plan.value,
    )
