from __future__ import annotations

import os
from datetime import date


class Settings:
    # Local development uses SQLite; Docker Compose overrides this with MySQL.
    database_url = os.getenv("DATABASE_URL", "sqlite:///./ai_trade.db")
    app_timezone = os.getenv("APP_TIMEZONE", "Asia/Shanghai")
    scheduler_hour = int(os.getenv("SCHEDULER_HOUR", "16"))
    scheduler_minute = int(os.getenv("SCHEDULER_MINUTE", "30"))
    history_start_date = date.fromisoformat(os.getenv("HISTORY_START_DATE", "2011-01-01"))


settings = Settings()
