from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field, model_validator


class UserCreate(BaseModel):
    login: str = Field(min_length=3, max_length=128)
    password: str = Field(min_length=8, max_length=128)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    api_key: str


class UserLogin(BaseModel):
    login: str
    password: str


class StatIn(BaseModel):
    cpu_usage: float = Field(ge=0.0, le=100.0)
    ram_used: int = Field(ge=0)
    ram_total: int = Field(gt=0)
    disk_used: int = Field(ge=0)
    disk_total: int = Field(gt=0)
    net_tx_bps: int = Field(ge=0, default=0)
    net_rx_bps: int = Field(ge=0, default=0)

    @model_validator(mode="after")
    def _validate_totals(self) -> "StatIn":
        if self.ram_used > self.ram_total:
            raise ValueError("ram_used cannot exceed ram_total")
        if self.disk_used > self.disk_total:
            raise ValueError("disk_used cannot exceed disk_total")
        return self


class StatOut(BaseModel):
    id: int
    cpu_usage: float
    ram_used: int
    ram_total: int
    disk_used: int
    disk_total: int
    net_tx_bps: int
    net_rx_bps: int
    timestamp: datetime


class HistoryQuery(BaseModel):
    frm: Optional[datetime] = Field(default=None)
    to: Optional[datetime] = Field(default=None)


class AlertSubscribeRequest(BaseModel):
    chat_id: str = Field(min_length=1, max_length=128)


class AlertUnsubscribeRequest(BaseModel):
    chat_id: str = Field(min_length=1, max_length=128)


class AlertOut(BaseModel):
    id: int
    severity: str
    message: str
    created_at: datetime


class ThresholdIn(BaseModel):
    metric: str
    min_value: float | None = None
    max_value: float | None = None


class ThresholdOut(BaseModel):
    metric: str
    min_value: float | None = None
    max_value: float | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None
