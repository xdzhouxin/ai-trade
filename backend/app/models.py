from __future__ import annotations

from datetime import date, datetime
from typing import Optional

from sqlalchemy import Boolean, Date, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


class Index(Base):
    __tablename__ = "indices"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(128))
    market: Mapped[str] = mapped_column(String(32), default="CN")
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    bars: Mapped[list["DailyBar"]] = relationship(back_populates="index", cascade="all, delete-orphan")


class DailyBar(Base):
    __tablename__ = "index_daily_bars"
    __table_args__ = (UniqueConstraint("index_id", "trade_date", name="uq_index_trade_date"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    index_id: Mapped[int] = mapped_column(ForeignKey("indices.id"), index=True)
    trade_date: Mapped[date] = mapped_column(Date, index=True)
    open: Mapped[float] = mapped_column(Float)
    high: Mapped[float] = mapped_column(Float)
    low: Mapped[float] = mapped_column(Float)
    close: Mapped[float] = mapped_column(Float)
    volume: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    amount: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    index: Mapped[Index] = relationship(back_populates="bars")


class Indicator(Base):
    __tablename__ = "index_indicators"
    __table_args__ = (UniqueConstraint("index_id", "trade_date", name="uq_indicator_trade_date"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    index_id: Mapped[int] = mapped_column(ForeignKey("indices.id"), index=True)
    trade_date: Mapped[date] = mapped_column(Date, index=True)
    dif: Mapped[float] = mapped_column(Float)
    dea: Mapped[float] = mapped_column(Float)
    histogram: Mapped[float] = mapped_column(Float)


class IndexScoreSnapshot(Base):
    __tablename__ = "index_score_snapshots"
    __table_args__ = (UniqueConstraint("index_id", "trade_date", "algorithm_version", name="uq_index_score_snapshot_version_date"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    index_id: Mapped[int] = mapped_column(ForeignKey("indices.id"), index=True)
    trade_date: Mapped[date] = mapped_column(Date, index=True)
    algorithm_version: Mapped[str] = mapped_column(String(16), default="v2", index=True)
    total_score: Mapped[int] = mapped_column(Integer)
    action: Mapped[str] = mapped_column(String(16))
    conclusion: Mapped[str] = mapped_column(String(32))
    factors_json: Mapped[str] = mapped_column(Text)


class ScreeningRule(Base):
    __tablename__ = "screening_rules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    key: Mapped[str] = mapped_column(String(64), unique=True)
    name: Mapped[str] = mapped_column(String(128))
    params_json: Mapped[str] = mapped_column(Text, default="{}")
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)


class AnalysisRun(Base):
    __tablename__ = "analysis_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    kind: Mapped[str] = mapped_column(String(32))
    status: Mapped[str] = mapped_column(String(32), default="running")
    as_of: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    started_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    finished_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    processed_count: Mapped[int] = mapped_column(Integer, default=0)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class AnalysisHit(Base):
    __tablename__ = "analysis_hits"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("analysis_runs.id"), index=True)
    rule_key: Mapped[str] = mapped_column(String(64), index=True)
    index_id: Mapped[int] = mapped_column(ForeignKey("indices.id"), index=True)
    trade_date: Mapped[date] = mapped_column(Date)
    metrics_json: Mapped[str] = mapped_column(Text, default="{}")
