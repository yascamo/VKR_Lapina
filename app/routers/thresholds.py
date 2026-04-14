from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..deps import get_db, require_user_any
from ..models import Threshold
from ..schemas import ThresholdIn, ThresholdOut


router = APIRouter(prefix="/api/thresholds", tags=["thresholds"])


@router.get("", response_model=list[ThresholdOut])
async def list_thresholds(current_user=Depends(require_user_any), db: AsyncSession = Depends(get_db)):
    rows = (await db.execute(select(Threshold).where(Threshold.user_id == current_user.id))).scalars().all()
    return [ThresholdOut(metric=r.metric, min_value=r.min_value, max_value=r.max_value, created_at=r.created_at, updated_at=r.updated_at) for r in rows]


@router.put("/{metric}")
async def set_threshold(metric: str, payload: ThresholdIn, current_user=Depends(require_user_any), db: AsyncSession = Depends(get_db)):
    # upsert threshold for given user and metric
    row = await db.scalar(select(Threshold).where(Threshold.user_id == current_user.id, Threshold.metric == metric))
    now = datetime.utcnow()
    if row:
        row.min_value = payload.min_value
        row.max_value = payload.max_value
        row.updated_at = now
        db.add(row)
    else:
        row = Threshold(user_id=current_user.id, metric=metric, min_value=payload.min_value, max_value=payload.max_value, created_at=now)
        db.add(row)
    await db.commit()
    return {"status": "ok", "metric": metric}
