from __future__ import annotations

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.config import settings


class Base(DeclarativeBase):
    pass


engine_options = {"pool_pre_ping": True}
if settings.database_url.startswith("sqlite"):
    engine_options["connect_args"] = {"check_same_thread": False}

engine = create_engine(settings.database_url, **engine_options)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def init_db() -> None:
    from app import models  # noqa: F401

    Base.metadata.create_all(bind=engine)
    if engine.dialect.name == "sqlite":
        _migrate_score_snapshots_sqlite()


def _migrate_score_snapshots_sqlite() -> None:
    inspector = inspect(engine)
    table_names = set(inspector.get_table_names())
    if "index_score_snapshots" not in table_names:
        return
    columns = {column["name"] for column in inspector.get_columns("index_score_snapshots")}
    if "index_score_snapshots_old" in table_names and "algorithm_version" in columns:
        with engine.begin() as connection:
            connection.execute(text("""
                INSERT INTO index_score_snapshots (index_id, trade_date, algorithm_version, total_score, action, conclusion, factors_json)
                SELECT old.index_id, old.trade_date, 'v2', old.total_score, old.action, old.conclusion, old.factors_json
                FROM index_score_snapshots_old old
                WHERE NOT EXISTS (
                    SELECT 1 FROM index_score_snapshots current
                    WHERE current.index_id = old.index_id
                    AND current.trade_date = old.trade_date
                    AND current.algorithm_version = 'v2'
                )
            """))
            connection.execute(text("DROP TABLE index_score_snapshots_old"))
        return
    if "algorithm_version" in columns:
        return
    with engine.begin() as connection:
        connection.execute(text("ALTER TABLE index_score_snapshots RENAME TO index_score_snapshots_old"))
        connection.execute(text("DROP INDEX IF EXISTS ix_index_score_snapshots_index_id"))
        connection.execute(text("DROP INDEX IF EXISTS ix_index_score_snapshots_trade_date"))
        Base.metadata.tables["index_score_snapshots"].create(bind=connection)
        connection.execute(text("""
            INSERT INTO index_score_snapshots (index_id, trade_date, algorithm_version, total_score, action, conclusion, factors_json)
            SELECT index_id, trade_date, 'v2', total_score, action, conclusion, factors_json
            FROM index_score_snapshots_old
        """))
        connection.execute(text("DROP TABLE index_score_snapshots_old"))
