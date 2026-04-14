from __future__ import annotations

from datetime import datetime, timedelta

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
import logging

from .config import settings
from .models import Alert, AlertSubscription, User
from .realtime import ws_manager

LOG = logging.getLogger(__name__)


async def handle_alert(db: AsyncSession, user_id: int, message: str, severity: str = "warning", stat_id: int | None = None) -> None:
    # Deduplicate: if same message for this user was sent recently, skip
    now = datetime.utcnow()
    window = timedelta(seconds=300)
    recent_cutoff = now - window
    recent = (await db.execute(select(Alert).where(Alert.user_id == user_id, Alert.message == message, Alert.created_at >= recent_cutoff)) ).scalars().first()
    if recent:
        LOG.info("Skipping duplicate alert for user %s (recent exists) : %s", user_id, message)
        return

    # store alert
    alert = Alert(user_id=user_id, stat_id=stat_id, severity=severity, message=message, created_at=now)
    db.add(alert)
    await db.commit()
    await db.refresh(alert)
    LOG.info("Stored alert for user %s: %s", user_id, message)

    # Broadcast to connected clients
    await ws_manager.broadcast_event(
        user_id=user_id,
        event_type="alert",
        payload={
            "id": alert.id,
            "severity": alert.severity,
            "message": alert.message,
            "created_at": alert.created_at.isoformat(),
        }
    )

    # find subscriptions
    rows = (await db.execute(select(AlertSubscription).where(AlertSubscription.user_id == user_id, AlertSubscription.enabled == True))).scalars().all()
    if not rows:
        return

    # If a telegram bot URL is configured, post message to it for each subscription
    if not settings.telegram_bot_url:
        LOG.debug("No telegram_bot_url configured, skipping delivery")
        return

    async with httpx.AsyncClient() as client:
        for sub in rows:
            payload = {"chat_id": sub.chat_id, "text": message}
            try:
                LOG.info("Sending alert to chat %s via %s", sub.chat_id, settings.telegram_bot_url)
                await client.post(settings.telegram_bot_url, json=payload, timeout=5.0)
            except Exception:
                LOG.exception("failed to deliver alert to chat %s", sub.chat_id)
                # best-effort; don't raise
                continue
