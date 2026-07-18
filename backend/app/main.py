from __future__ import annotations

import json
from datetime import date, datetime, timedelta
from typing import Optional

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import SessionLocal, init_db
from app.config import settings
from app.models import AnalysisHit, AnalysisRun, DailyBar, Index, Indicator
from app.providers import AkShareProvider
from app.schemas import BarResponse, IndexResponse, IndicatorResponse, JobResponse
from app.services import analyze_indices, calculate_indicators, choose_sync_start, seed_indices, sync_index

app = FastAPI(title="AI Trade Assistant", version="0.1.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


def get_session():
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


@app.on_event("startup")
def startup() -> None:
    init_db()
    session = SessionLocal()
    try:
        seed_indices(session)
    finally:
        session.close()


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/indices", response_model=list[IndexResponse])
def list_indices(session: Session = Depends(get_session)):
    result = []
    for index in session.scalars(select(Index).where(Index.enabled.is_(True)).order_by(Index.name)):
        latest = session.scalar(select(DailyBar).where(DailyBar.index_id == index.id).order_by(DailyBar.trade_date.desc()))
        result.append(IndexResponse(code=index.code, name=index.name, market=index.market, latest_date=latest.trade_date if latest else None, latest_close=latest.close if latest else None))
    return result


def find_index(code: str, session: Session) -> Index:
    index = session.scalar(select(Index).where(Index.code == code))
    if not index:
        raise HTTPException(status_code=404, detail="index not found")
    return index


@app.get("/api/indices/{code}/bars", response_model=list[BarResponse])
def get_bars(code: str, from_: Optional[date] = Query(None, alias="from"), to: Optional[date] = None, session: Session = Depends(get_session)):
    index = find_index(code, session)
    query = select(DailyBar).where(DailyBar.index_id == index.id).order_by(DailyBar.trade_date)
    if from_:
        query = query.where(DailyBar.trade_date >= from_)
    if to:
        query = query.where(DailyBar.trade_date <= to)
    return [BarResponse(date=bar.trade_date, open=bar.open, high=bar.high, low=bar.low, close=bar.close, volume=bar.volume, amount=bar.amount) for bar in session.scalars(query)]


@app.get("/api/indices/{code}/indicators", response_model=list[IndicatorResponse])
def get_indicators(code: str, from_: Optional[date] = Query(None, alias="from"), to: Optional[date] = None, session: Session = Depends(get_session)):
    index = find_index(code, session)
    query = select(Indicator).where(Indicator.index_id == index.id).order_by(Indicator.trade_date)
    if from_:
        query = query.where(Indicator.trade_date >= from_)
    if to:
        query = query.where(Indicator.trade_date <= to)
    return [IndicatorResponse(date=item.trade_date, dif=item.dif, dea=item.dea, histogram=item.histogram) for item in session.scalars(query)]


@app.get("/api/screenings")
def get_screenings(rule: Optional[str] = None, as_of: Optional[date] = None, session: Session = Depends(get_session)):
    query = select(AnalysisHit, AnalysisRun, Index).join(AnalysisRun, AnalysisHit.run_id == AnalysisRun.id).join(Index, AnalysisHit.index_id == Index.id).order_by(AnalysisHit.trade_date.desc())
    if rule:
        query = query.where(AnalysisHit.rule_key == rule)
    if as_of:
        query = query.where(AnalysisRun.as_of == as_of)
    return [{"rule": hit.rule_key, "code": index.code, "name": index.name, "date": hit.trade_date, "metrics": json.loads(hit.metrics_json)} for hit, _, index in session.execute(query)]


def run_job(kind: str, session: Session) -> AnalysisRun:
    if kind == "analyze":
        return analyze_indices(session)

    run = AnalysisRun(kind=kind, status="running")
    session.add(run)
    session.commit()
    try:
        if kind == "sync":
            provider = AkShareProvider()
            for index in session.scalars(select(Index).where(Index.enabled.is_(True))):
                earliest = session.scalar(select(DailyBar).where(DailyBar.index_id == index.id).order_by(DailyBar.trade_date))
                latest = session.scalar(select(DailyBar).where(DailyBar.index_id == index.id).order_by(DailyBar.trade_date.desc()))
                start = choose_sync_start(earliest.trade_date if earliest else None, latest.trade_date if latest else None, settings.history_start_date)
                run.processed_count += sync_index(session, index, provider, start=start)
                calculate_indicators(session, index)
            run.status = "success"
    except Exception as exc:
        run.status = "failed"
        run.error_message = str(exc)
    run.finished_at = datetime.utcnow()
    session.commit()
    return run


@app.post("/api/jobs/{kind}", response_model=JobResponse)
def create_job(kind: str, session: Session = Depends(get_session)):
    if kind not in {"sync", "analyze"}:
        raise HTTPException(status_code=400, detail="unsupported job")
    return run_job(kind, session)


@app.get("/api/jobs/{job_id}", response_model=JobResponse)
def get_job(job_id: int, session: Session = Depends(get_session)):
    run = session.get(AnalysisRun, job_id)
    if not run:
        raise HTTPException(status_code=404, detail="job not found")
    return run
