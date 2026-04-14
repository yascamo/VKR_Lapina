from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
from sqlalchemy import and_, desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..deps import SlidingWindowRateLimiter, get_db, require_user_any
from ..models import Stat, User, Threshold
from ..realtime import ws_manager
from ..alerts import handle_alert
from ..schemas import HistoryQuery, StatIn, StatOut


router = APIRouter(prefix="/api/stats", tags=["stats"])

stats_limiter = SlidingWindowRateLimiter(max_events=120, window_seconds=60)


@router.post("", status_code=status.HTTP_202_ACCEPTED)
async def push_stats(payload: StatIn, x_api_key: str | None = Header(default=None, alias="X-API-Key"), db: AsyncSession = Depends(get_db)):
    if not x_api_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing X-API-Key header")
    if not stats_limiter.allow(f"stats:{x_api_key}"):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="Rate limit exceeded")

    user = await db.scalar(select(User).where(User.api_key == x_api_key))
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid API key")

    stat = Stat(
        user_id=user.id,
        cpu_usage=payload.cpu_usage,
        ram_used=payload.ram_used,
        ram_total=payload.ram_total,
        disk_used=payload.disk_used,
        disk_total=payload.disk_total,
        net_tx_bps=payload.net_tx_bps,
        net_rx_bps=payload.net_rx_bps,
        timestamp=datetime.utcnow(),
    )
    db.add(stat)
    await db.commit()
    await db.refresh(stat)

    # Broadcast to websocket subscribers
    await ws_manager.broadcast_latest(user_id=user.id, stat=StatOut(
        id=stat.id,
        cpu_usage=stat.cpu_usage,
        ram_used=stat.ram_used,
        ram_total=stat.ram_total,
        disk_used=stat.disk_used,
        disk_total=stat.disk_total,
        net_tx_bps=stat.net_tx_bps,
        net_rx_bps=stat.net_rx_bps,
        timestamp=stat.timestamp,
    ).model_dump(mode="json"))

    # Anomaly detection using user-configured thresholds
    try:
        rows = (await db.execute(select(Threshold).where(Threshold.user_id == user.id))).scalars().all()
        thr = {r.metric: r for r in rows}

        # CPU: compare cpu_usage directly to threshold max_value (percent)
        cpu_thr = thr.get('cpu')
        if cpu_thr and cpu_thr.max_value is not None and stat.cpu_usage >= cpu_thr.max_value:
            await handle_alert(db, user.id, f"Превышен порог CPU: {stat.cpu_usage:.1f}% (порог {cpu_thr.max_value}%)", "critical", stat.id)

        # RAM: threshold max_value assumed to be percent of usage
        ram_thr = thr.get('ram')
        if ram_thr and ram_thr.max_value is not None and stat.ram_total:
            ram_pct = stat.ram_used / stat.ram_total * 100
            if ram_pct >= ram_thr.max_value:
                await handle_alert(db, user.id, f"Превышен порог RAM: {ram_pct:.1f}% (порог {ram_thr.max_value}%)", "warning", stat.id)

        # Disk: threshold max_value assumed to be percent
        disk_thr = thr.get('disk')
        if disk_thr and disk_thr.max_value is not None and stat.disk_total:
            disk_pct = stat.disk_used / stat.disk_total * 100
            if disk_pct >= disk_thr.max_value:
                await handle_alert(db, user.id, f"Превышен порог диска: {disk_pct:.1f}% (порог {disk_thr.max_value}%)", "warning", stat.id)

        # Fallback hardcoded rules if no thresholds present
        if not cpu_thr and stat.cpu_usage >= 90.0:
            await handle_alert(db, user.id, f"Высокая загрузка CPU: {stat.cpu_usage:.1f}%", "critical", stat.id)
        if not ram_thr and stat.ram_total and (stat.ram_used / stat.ram_total) >= 0.9:
            pct = round(stat.ram_used / stat.ram_total * 100, 1)
            await handle_alert(db, user.id, f"Высокое использование RAM: {pct}%", "warning", stat.id)
        if not disk_thr and stat.disk_total and (stat.disk_used / stat.disk_total) >= 0.95:
            pct = round(stat.disk_used / stat.disk_total * 100, 1)
            await handle_alert(db, user.id, f"Высокое использование диска: {pct}%", "warning", stat.id)
    except Exception:
        # never fail the stats ingestion because of alerts
        pass

    return {"status": "accepted"}


@router.get("/history", response_model=list[StatOut])
async def get_history(
    frm: datetime | None = Query(default=None, alias="from"),
    to: datetime | None = Query(default=None, alias="to"),
    limit: int = Query(default=1000, ge=1, le=10000),
    current_user: User = Depends(require_user_any),
    db: AsyncSession = Depends(get_db),
):
    if frm and to and frm > to:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid time range")

    conds = [Stat.user_id == current_user.id]
    if frm:
        conds.append(Stat.timestamp >= frm)
    if to:
        conds.append(Stat.timestamp <= to)

    rows = (await db.execute(
        select(Stat).where(and_(*conds)
                           ).order_by(desc(Stat.timestamp)).limit(limit)
    )).scalars().all()

    return [
        StatOut(
            id=row.id,
            cpu_usage=row.cpu_usage,
            ram_used=row.ram_used,
            ram_total=row.ram_total,
            disk_used=row.disk_used,
            disk_total=row.disk_total,
            net_tx_bps=row.net_tx_bps,
            net_rx_bps=row.net_rx_bps,
            timestamp=row.timestamp,
        )
        for row in rows
    ]
