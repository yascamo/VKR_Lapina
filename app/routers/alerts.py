from __future__ import annotations

from fastapi import APIRouter, Depends, Header, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc

from ..deps import get_db, require_user_any
from ..models import AlertSubscription, Alert
from ..schemas import AlertSubscribeRequest, AlertUnsubscribeRequest, AlertOut
from ..config import settings


router = APIRouter(prefix="/api/alerts", tags=["alerts"])


@router.post("/subscribe", status_code=status.HTTP_201_CREATED)
async def subscribe(payload: AlertSubscribeRequest, current_user=Depends(require_user_any), db: AsyncSession = Depends(get_db)):
    # create subscription if not exists
    existing = await db.scalar(select(AlertSubscription).where(AlertSubscription.user_id == current_user.id, AlertSubscription.chat_id == payload.chat_id))
    if existing:
        return {"status": "already_subscribed"}
    sub = AlertSubscription(user_id=current_user.id, chat_id=payload.chat_id, enabled=True)
    db.add(sub)
    await db.commit()
    await db.refresh(sub)
    return {"status": "subscribed", "chat_id": payload.chat_id}


@router.post("/unsubscribe")
async def unsubscribe(payload: AlertUnsubscribeRequest, current_user=Depends(require_user_any), db: AsyncSession = Depends(get_db)):
    row = await db.scalar(select(AlertSubscription).where(AlertSubscription.user_id == current_user.id, AlertSubscription.chat_id == payload.chat_id))
    if not row:
        return {"status": "not_found"}
    await db.delete(row)
    await db.commit()
    return {"status": "unsubscribed", "chat_id": payload.chat_id}


@router.get("/subscriptions")
async def list_subscriptions(current_user=Depends(require_user_any), db: AsyncSession = Depends(get_db)):
    rows = (await db.execute(select(AlertSubscription).where(AlertSubscription.user_id == current_user.id))).scalars().all()
    return [{"chat_id": r.chat_id, "enabled": bool(r.enabled), "created_at": r.created_at.isoformat()} for r in rows]


@router.get("/list", response_model=list[AlertOut])
async def list_alerts(limit: int = 100, current_user=Depends(require_user_any), db: AsyncSession = Depends(get_db)):
    rows = (await db.execute(select(Alert).where(Alert.user_id == current_user.id).order_by(desc(Alert.created_at)).limit(limit))).scalars().all()
    return [AlertOut(id=r.id, severity=r.severity, message=r.message, created_at=r.created_at) for r in rows]


# Relay endpoint that can be used by a local bot if needed. Protected by shared secret.
@router.post("/relay")
async def relay_to_chat(x_bot_secret: str | None = Header(default=None, alias="X-BOT-SECRET"), chat_id: str | None = None, text: str | None = None):
    if not settings.telegram_bot_secret:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Bot relay not configured")
    if not x_bot_secret or x_bot_secret != settings.telegram_bot_secret:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid bot secret")
    if not chat_id or not text:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing chat_id or text")
    # This endpoint simply returns the payload for the bot to process; actual send should be done by the bot.
    return {"chat_id": chat_id, "text": text}
