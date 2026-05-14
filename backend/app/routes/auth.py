from fastapi import APIRouter, Depends

from app.schemas import AuthRequest, AuthResponse, UserPublic
from app.services.auth import (
    authenticate_user,
    create_access_token,
    create_user,
    get_current_user,
    user_to_public,
)

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/signup", response_model=AuthResponse)
def signup(payload: AuthRequest) -> AuthResponse:
    user = create_user(email=payload.email, password=payload.password)
    token = create_access_token(user_id=user.id, email=user.email)
    return AuthResponse(access_token=token, user=user)


@router.post("/login", response_model=AuthResponse)
def login(payload: AuthRequest) -> AuthResponse:
    user = authenticate_user(email=payload.email, password=payload.password)
    user_public = user_to_public(user)
    token = create_access_token(user_id=user_public.id, email=user_public.email)
    return AuthResponse(access_token=token, user=user_public)


@router.get("/me", response_model=UserPublic)
def me(current_user=Depends(get_current_user)) -> UserPublic:
    return user_to_public(current_user)
