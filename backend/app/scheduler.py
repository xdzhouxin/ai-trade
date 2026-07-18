from __future__ import annotations

from apscheduler.schedulers.blocking import BlockingScheduler

from app.config import settings
from app.db import SessionLocal, init_db
from app.main import run_job
from app.services import seed_indices


def execute_daily() -> None:
    session = SessionLocal()
    try:
        run_job("sync", session)
        run_job("analyze", session)
    finally:
        session.close()


if __name__ == "__main__":
    init_db()
    session = SessionLocal()
    try:
        seed_indices(session)
    finally:
        session.close()
    scheduler = BlockingScheduler(timezone=settings.app_timezone)
    scheduler.add_job(execute_daily, "cron", day_of_week="mon-fri", hour=settings.scheduler_hour, minute=settings.scheduler_minute, id="daily-analysis", replace_existing=True)
    scheduler.start()

