import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.models import User, UserRole
from app.db.session import get_db
from app.deps.auth import get_current_user
from app.models.schemas import (
    LogoutResponse,
    LoginRequest,
    RegisterRequest,
    RegisterResponse,
    TokenResponse,
    UserOut,
)
from app.services import user_cache_service
from app.services.auth_service import (
    authenticate_user,
    create_access_token,
    register_user,
    user_to_out,
)

router = APIRouter(tags=["auth"])
logger = logging.getLogger("doctorgerman.auth")


@router.post("/api/auth/login", response_model=TokenResponse)
def login(body: LoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    user, login_error = authenticate_user(db, body.email, body.password)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid email or password")
    if login_error:
        raise HTTPException(status_code=403, detail=login_error)
    token = create_access_token(user.id, user.role)
    logger.info("User logged in | email=%s role=%s", user.email, user.role.value)
    return TokenResponse(
        access_token=token,
        user=user_to_out(user),
    )


@router.post("/api/auth/register", response_model=RegisterResponse, status_code=201)
def register(body: RegisterRequest, db: Session = Depends(get_db)) -> RegisterResponse:
    try:
        user = register_user(
            db,
            email=body.email,
            username=body.username,
            password=body.password,
            role=UserRole.user,
        )
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e)) from e

    logger.info("User registered (pending approval) | email=%s", user.email)
    return RegisterResponse(
        message="Account created. An admin must approve your account before you can sign in.",
        email=user.email,
    )


@router.get("/api/auth/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)) -> UserOut:
    return user_to_out(user)


@router.post("/api/auth/logout", response_model=LogoutResponse)
def logout(user: User = Depends(get_current_user)) -> LogoutResponse:
    removed = user_cache_service.purge_user_cache(user.id)
    logger.info("User logged out | email=%s cache_files_removed=%d", user.email, removed)
    return LogoutResponse(message="Signed out.", cache_files_removed=removed)
