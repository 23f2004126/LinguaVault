from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional
from uuid import uuid4

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select

from app.config import get_settings
from app.db import SessionLocal
from app.models import UserModel
from app.schemas import UserPublic

_security = HTTPBearer(auto_error=False)


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def hash_password(password: str, *, salt: Optional[str] = None) -> str:
    raw_salt = salt or secrets.token_hex(16)
    derived = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), raw_salt.encode("utf-8"), 120000)
    return f"{raw_salt}${base64.b64encode(derived).decode('utf-8')}"


def verify_password(password: str, password_hash: str) -> bool:
    try:
        salt, expected = password_hash.split("$", 1)
    except ValueError:
        return False
    candidate = hash_password(password, salt=salt)
    return hmac.compare_digest(candidate, f"{salt}${expected}")


def create_access_token(*, user_id: str, email: str) -> str:
    settings = get_settings()
    payload = {
        "sub": user_id,
        "email": email,
        "exp": utcnow() + timedelta(minutes=settings.access_token_expire_minutes),
    }
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> dict[str, str]:
    settings = get_settings()
    try:
        payload = jwt.decode(token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm])
    except jwt.PyJWTError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token") from exc
    return payload


def get_user_from_token(token: str) -> UserModel:
    payload = decode_access_token(token)
    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")

    with SessionLocal() as session:
        user = session.get(UserModel, user_id)
        if not user:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")
        session.expunge(user)
        return user


def user_to_public(user: UserModel) -> UserPublic:
    return UserPublic(id=user.id, email=user.email, created_at=user.created_at)


def get_user_by_email(email: str) -> Optional[UserModel]:
    normalized = email.strip().lower()
    with SessionLocal() as session:
        return session.scalar(select(UserModel).where(UserModel.email == normalized))


def create_user(*, email: str, password: str) -> UserPublic:
    normalized = email.strip().lower()
    if get_user_by_email(normalized):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Email already registered")

    with SessionLocal() as session:
        user = UserModel(
            id=f"user_{uuid4().hex[:8]}",
            email=normalized,
            password_hash=hash_password(password),
            created_at=utcnow(),
        )
        session.add(user)
        session.commit()
        session.refresh(user)
        return user_to_public(user)


def authenticate_user(*, email: str, password: str) -> UserModel:
    normalized = email.strip().lower()
    with SessionLocal() as session:
        user = session.scalar(select(UserModel).where(UserModel.email == normalized))
        if not user or not verify_password(password, user.password_hash):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")
        session.expunge(user)
        return user


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(_security),
) -> UserModel:
    if credentials is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required")
    return get_user_from_token(credentials.credentials)


def get_optional_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(_security),
) -> Optional[UserModel]:
    if credentials is None:
        return None
    return get_user_from_token(credentials.credentials)
