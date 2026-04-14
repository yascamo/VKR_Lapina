from __future__ import annotations

import time
from collections import defaultdict, deque
from datetime import datetime
from typing import AsyncGenerator

from fastapi import Depends, Header, HTTPException, Request, WebSocket, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .database import SessionLocal
from .models import User
from .security import decode_token


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with SessionLocal() as session:
        yield session


# Simple in-memory sliding window rate limiter
class SlidingWindowRateLimiter:
    def __init__(self, max_events: int, window_seconds: int) -> None:
        self.max_events = max_events
        self.window_seconds = window_seconds
        self._events = defaultdict(deque)

    def allow(self, key: str) -> bool:
        now = time.time()
        q = self._events[key]
        while q and now - q[0] > self.window_seconds:
            q.popleft()
        if len(q) >= self.max_events:
            return False
        q.append(now)
        return True


async def require_jwt(request: Request, authorization: str | None = Header(default=None), db: AsyncSession = Depends(get_db)) -> User:
    token = None
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization.split(" ", 1)[1]
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing Authorization header")
    payload = decode_token(token)
    sub = payload.get("sub")
    if not sub:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token payload")
    user = await db.scalar(select(User).where(User.login == sub))
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")
    return user


async def require_jwt_ws(websocket: WebSocket, db: AsyncSession) -> User:
    token = websocket.query_params.get("token")
    if not token:
        # Fallback to header for WebSocket
        auth = websocket.headers.get("Authorization")
        if auth and auth.lower().startswith("bearer "):
            token = auth.split(" ", 1)[1]
    if not token:
        await websocket.close(code=4401)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing token")
    payload = decode_token(token)
    sub = payload.get("sub")
    if not sub:
        await websocket.close(code=4401)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")
    user = await db.scalar(select(User).where(User.login == sub))
    if not user:
        await websocket.close(code=4403)
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="User not found")
    return user


async def require_api_key(x_api_key: str | None = Header(default=None, alias="X-API-Key"), db: AsyncSession = Depends(get_db)) -> User:
    if not x_api_key:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing X-API-Key header")
    user = await db.scalar(select(User).where(User.api_key == x_api_key))
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid API key")
    return user


async def require_user_any(authorization: str | None = Header(default=None), x_api_key: str | None = Header(default=None, alias="X-API-Key"), db: AsyncSession = Depends(get_db)) -> User:
    """Allow authentication by either X-API-Key (agents or user API key) or Bearer JWT (web UI)."""
    # Try API key first
    if x_api_key:
        user = await db.scalar(select(User).where(User.api_key == x_api_key))
        if user:
            return user

    # Try bearer token
    token = None
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization.split(" ", 1)[1]
    if token:
        payload = decode_token(token)
        sub = payload.get("sub")
        if sub:
            user = await db.scalar(select(User).where(User.login == sub))
            if user:
                return user

    raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing or invalid credentials")


