from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..deps import SlidingWindowRateLimiter, get_db
from ..models import User
from ..schemas import TokenResponse, UserCreate, UserLogin
from ..security import create_access_token, generate_api_key, hash_password, verify_password


logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/auth", tags=["auth"])


login_limiter = SlidingWindowRateLimiter(max_events=20, window_seconds=60)


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
async def register(payload: UserCreate, db: AsyncSession = Depends(get_db)):
    # Ensure unique login
    existing = await db.scalar(select(User).where(User.login == payload.login))
    if existing:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Login already exists")
    user = User(
        login=payload.login,
        password_hash=hash_password(payload.password),
        api_key=generate_api_key(),
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    token = create_access_token(sub=user.login)
    return TokenResponse(access_token=token, api_key=user.api_key)


@router.post("/login", response_model=TokenResponse)
async def login(payload: UserLogin, db: AsyncSession = Depends(get_db)):
    # Rate limit by login
    if not login_limiter.allow(f"login:{payload.login}"):
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="Too many attempts")

    user = await db.scalar(select(User).where(User.login == payload.login))
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")
    token = create_access_token(sub=user.login)
    return TokenResponse(access_token=token, api_key=user.api_key)


