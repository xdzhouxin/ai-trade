from __future__ import annotations

from datetime import date, datetime
from typing import Any, Optional

from pydantic import BaseModel


class IndexResponse(BaseModel):
    code: str
    name: str
    market: str
    latest_date: Optional[date] = None
    latest_close: Optional[float] = None


class BarResponse(BaseModel):
    date: date
    open: float
    high: float
    low: float
    close: float
    volume: Optional[float] = None
    amount: Optional[float] = None


class IndicatorResponse(BaseModel):
    date: date
    dif: float
    dea: float
    histogram: float


class JobResponse(BaseModel):
    id: int
    kind: str
    status: str
    processed_count: int
    error_message: Optional[str] = None
    started_at: datetime
    finished_at: Optional[datetime] = None

