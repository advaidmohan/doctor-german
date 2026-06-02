import logging

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.deps.auth import require_admin
from app.db.models import User, UserPlan, UserRole
from app.models.schemas import (
    AdminCreateUserRequest,
    BulkUserActionRequest,
    BulkUserActionResponse,
    SentenceCreate,
    SentenceListResponse,
    SentenceOut,
    SentenceUpdate,
    UserAdminOut,
    UserListResponse,
    UserPlanChangeRequest,
    UserRoleChangeRequest,
)
from app.services import config_loader, sentence_db, user_admin_service

router = APIRouter(tags=["admin"], prefix="/api/admin")
logger = logging.getLogger("doctorgerman.admin")


@router.get("/users", response_model=UserListResponse)
def admin_list_users(
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> UserListResponse:
    users = user_admin_service.list_users(db)
    pending = sum(1 for u in users if not u.is_approved and u.role != "admin")
    return UserListResponse(users=users, total=len(users), pending_count=pending)


@router.post("/users", response_model=UserAdminOut, status_code=201)
def admin_create_user(
    body: AdminCreateUserRequest,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> UserAdminOut:
    created = user_admin_service.create_user(db, body)
    logger.info("Admin %s created user %s", admin.email, created.email)
    return created


@router.post("/users/bulk", response_model=BulkUserActionResponse)
def admin_bulk_user_action(
    body: BulkUserActionRequest,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> BulkUserActionResponse:
    if body.action == "approve":
        updated = user_admin_service.approve_users(db, body.user_ids)
    else:
        updated = user_admin_service.revoke_users(db, body.user_ids)
    logger.info(
        "Admin %s %sd %d user(s)",
        admin.email,
        body.action,
        updated,
    )
    return BulkUserActionResponse(updated=updated, action=body.action)


@router.patch("/users/{user_id}/role", response_model=UserAdminOut)
def admin_set_user_role(
    user_id: str,
    body: UserRoleChangeRequest,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> UserAdminOut:
    new_role = UserRole(body.role)
    updated = user_admin_service.set_user_role(db, user_id, new_role)
    logger.info(
        "Admin %s set role=%s for user_id=%s",
        admin.email,
        new_role.value,
        user_id,
    )
    return updated


@router.patch("/users/{user_id}/plan", response_model=UserAdminOut)
def admin_set_user_plan(
    user_id: str,
    body: UserPlanChangeRequest,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> UserAdminOut:
    new_plan = UserPlan(body.plan)
    updated = user_admin_service.set_user_plan(db, user_id, new_plan)
    logger.info(
        "Admin %s set plan=%s for user_id=%s",
        admin.email,
        new_plan.value,
        user_id,
    )
    return updated


@router.get("/sentences", response_model=SentenceListResponse)
def admin_list_sentences(
    lang: str | None = None,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> SentenceListResponse:
    lang = lang or config_loader.get_default_language()
    sentences = sentence_db.list_all(db, lang)
    return SentenceListResponse(sentences=sentences, total=len(sentences))


@router.post("/sentences", response_model=SentenceOut, status_code=201)
def admin_create_sentence(
    body: SentenceCreate,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> SentenceOut:
    created = sentence_db.create_sentence(db, body)
    logger.info("Admin created sentence | id=%s", created.id)
    return created


@router.put("/sentences/{sentence_id}", response_model=SentenceOut)
def admin_update_sentence(
    sentence_id: str,
    body: SentenceUpdate,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> SentenceOut:
    updated = sentence_db.update_sentence(db, sentence_id, body)
    logger.info("Admin updated sentence | id=%s", sentence_id)
    return updated


@router.delete("/sentences/{sentence_id}", status_code=204)
def admin_delete_sentence(
    sentence_id: str,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> None:
    sentence_db.delete_sentence(db, sentence_id)
    logger.info("Admin deleted sentence | id=%s", sentence_id)
