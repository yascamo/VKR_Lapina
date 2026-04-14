from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import SessionLocal
from ..deps import require_jwt_ws
from ..models import User
from ..realtime import ws_manager


logger = logging.getLogger(__name__)
router = APIRouter()


async def get_db_ws() -> AsyncSession:
    async with SessionLocal() as session:
        yield session


@router.websocket("/ws/stats")
async def ws_stats(websocket: WebSocket):
    # Create DB session for auth only, then close
    async with SessionLocal() as db:
        user: User = await require_jwt_ws(websocket, db)
    await ws_manager.connect(user_id=user.id, websocket=websocket)
    try:
        # Keep the connection alive; client doesn't need to send anything
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        await ws_manager.disconnect(user_id=user.id, websocket=websocket)


