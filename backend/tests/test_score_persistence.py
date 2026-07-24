import json
import unittest
from datetime import date, timedelta

from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.db import Base
from app.models import DailyBar, Index, IndexScoreSnapshot
from app.services import persist_score_history


class ScorePersistenceTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(self.engine)
        self.session = sessionmaker(bind=self.engine)()
        self.index = Index(code="000300", name="沪深300", market="CN")
        self.session.add(self.index)
        self.session.flush()
        self.session.add_all([
            DailyBar(
                index_id=self.index.id,
                trade_date=date(2026, 1, 1) + timedelta(days=offset),
                open=100 + offset,
                high=101 + offset,
                low=99 + offset,
                close=100 + offset,
                volume=1000,
            )
            for offset in range(70)
        ])
        self.session.add(IndexScoreSnapshot(
            index_id=self.index.id,
            trade_date=date(2026, 1, 26),
            total_score=60,
            action="buy",
            conclusion="买入",
            factors_json=json.dumps([{"key": "bias", "name": "乖离率", "score": 20, "max_score": 20, "detail": "V1 快照"}]),
        ))
        self.session.commit()

    def tearDown(self):
        self.session.close()
        self.engine.dispose()

    def test_sync_persists_each_available_daily_score_without_duplicates(self):
        persist_score_history(self.session, self.index)
        persist_score_history(self.session, self.index)

        snapshots = list(self.session.scalars(select(IndexScoreSnapshot).order_by(IndexScoreSnapshot.algorithm_version, IndexScoreSnapshot.trade_date)))

        self.assertEqual(len(snapshots), 22)
        self.assertEqual(snapshots[0].trade_date, date(2026, 3, 1))
        self.assertEqual(snapshots[10].trade_date, date(2026, 3, 11))
        self.assertEqual({snapshot.algorithm_version for snapshot in snapshots}, {"v2", "v3"})
        self.assertEqual(len(json.loads(snapshots[-1].factors_json)), 5)
