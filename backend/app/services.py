from __future__ import annotations

import json
from datetime import date, datetime, timedelta
from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.indicators import macd
from app.models import AnalysisHit, AnalysisRun, DailyBar, Index, Indicator
from app.providers import DEFAULT_INDICES, DataProvider, IndexInfo
from app.screening import recent_above_water_cross, thirty_day_growth


def choose_sync_start(earliest: Optional[date], latest: Optional[date], history_start: date) -> date:
    if earliest is None or earliest > history_start + timedelta(days=14):
        return history_start
    if latest is None:
        return history_start
    return max(history_start, latest - timedelta(days=7))


def seed_indices(session: Session) -> None:
    for item in DEFAULT_INDICES:
        if not session.scalar(select(Index).where(Index.code == item.code)):
            session.add(Index(code=item.code, name=item.name, market=item.market))
    session.commit()


def sync_index(session: Session, index: Index, provider: DataProvider, start: Optional[date] = None, end: Optional[date] = None) -> int:
    info = IndexInfo(index.code, index.name, index.market)
    count = 0
    for item in provider.list_bars(info, start=start, end=end):
        existing = session.scalar(select(DailyBar).where(DailyBar.index_id == index.id, DailyBar.trade_date == item.trade_date))
        if existing:
            existing.open, existing.high, existing.low, existing.close = item.open, item.high, item.low, item.close
            existing.volume, existing.amount = item.volume, item.amount
        else:
            session.add(DailyBar(index_id=index.id, trade_date=item.trade_date, open=item.open, high=item.high, low=item.low, close=item.close, volume=item.volume, amount=item.amount))
        count += 1
    session.commit()
    return count


def calculate_indicators(session: Session, index: Index) -> int:
    bars = list(session.scalars(select(DailyBar).where(DailyBar.index_id == index.id).order_by(DailyBar.trade_date)))
    values = macd([bar.close for bar in bars])
    for bar, result in zip(bars, values):
        existing = session.scalar(select(Indicator).where(Indicator.index_id == index.id, Indicator.trade_date == bar.trade_date))
        if existing:
            existing.dif, existing.dea, existing.histogram = result["dif"], result["dea"], result["histogram"]
        else:
            session.add(Indicator(index_id=index.id, trade_date=bar.trade_date, dif=result["dif"], dea=result["dea"], histogram=result["histogram"]))
    session.commit()
    return len(values)


def analyze_indices(session: Session, as_of: Optional[date] = None) -> AnalysisRun:
    run = AnalysisRun(kind="screening", status="running", as_of=as_of or date.today())
    session.add(run)
    session.flush()
    for index in session.scalars(select(Index).where(Index.enabled.is_(True))):
        bars = list(session.scalars(select(DailyBar).where(DailyBar.index_id == index.id).order_by(DailyBar.trade_date)))
        indicators = list(session.scalars(select(Indicator).where(Indicator.index_id == index.id).order_by(Indicator.trade_date)))
        if not bars or not indicators:
            continue
        latest_date = bars[-1].trade_date
        if recent_above_water_cross([{"dif": item.dif, "dea": item.dea} for item in indicators]):
            session.add(AnalysisHit(run_id=run.id, rule_key="macd_water_cross", index_id=index.id, trade_date=latest_date, metrics_json=json.dumps({"dif": indicators[-1].dif, "dea": indicators[-1].dea})))
        growth = thirty_day_growth([bar.close for bar in bars])
        if growth["eligible"]:
            session.add(AnalysisHit(run_id=run.id, rule_key="thirty_day_growth", index_id=index.id, trade_date=latest_date, metrics_json=json.dumps(growth)))
        run.processed_count += 1
    run.status = "success"
    run.finished_at = datetime.utcnow()
    session.commit()
    return run
