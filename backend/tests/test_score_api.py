import unittest
import json
from datetime import date, timedelta

from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db import Base
from app.main import get_index_score, get_index_score_history, get_index_strategy_backtest, get_score_backtest, list_score_models
from app.models import DailyBar, Index, IndexScoreSnapshot


class ScoreSession:
    def __init__(self, index, bars, snapshots=None):
        self.index = index
        self.bars = bars
        self.snapshots = snapshots or []

    def scalar(self, query):
        entity = query.column_descriptions[0].get("entity")
        return self.index if entity is Index else None

    def scalars(self, query):
        entity = query.column_descriptions[0].get("entity")
        return self.snapshots if entity is IndexScoreSnapshot else self.bars


class IndexScoreApiTests(unittest.TestCase):
    def test_score_models_endpoint_returns_supported_versions(self):
        response = list_score_models()

        self.assertEqual([item.version for item in response], ["v2", "v3"])
        self.assertEqual(response[0].label, "V2")
        self.assertTrue(response[0].is_default)

    def test_score_endpoint_returns_current_index_score_details(self):
        index = Index(id=1, code="000300", name="沪深300", market="CN")
        bars = [
            DailyBar(
                index_id=1,
                trade_date=date(2026, 1, 1) + timedelta(days=offset),
                open=100 + offset * 0.2,
                high=101 + offset * 0.2,
                low=99 + offset * 0.2,
                close=100 + offset * 0.2,
                volume=1000,
            )
            for offset in range(70)
        ]

        response = get_index_score("000300", ScoreSession(index, bars))

        self.assertTrue(response.available)
        self.assertEqual(response.code, "000300")
        self.assertEqual(response.score_date, bars[-1].trade_date)
        self.assertEqual(len(response.factors), 5)
        self.assertIn(response.action, {"buy", "watch", "reduce", "sell"})

    def test_score_history_endpoint_returns_daily_score_snapshots(self):
        index = Index(id=1, code="000300", name="沪深300", market="CN")
        bars = [
            DailyBar(
                index_id=1,
                trade_date=date(2026, 1, 1) + timedelta(days=offset),
                open=100 + offset * 0.2,
                high=101 + offset * 0.2,
                low=99 + offset * 0.2,
                close=100 + offset * 0.2,
                volume=1000,
            )
            for offset in range(30)
        ]

        snapshot = IndexScoreSnapshot(
            index_id=1,
            trade_date=bars[-1].trade_date,
            total_score=88,
            action="buy",
            conclusion="强烈买入",
            factors_json=json.dumps([{"key": "trend", "name": "趋势", "score": 30, "max_score": 30, "detail": "多头"}]),
        )

        response = get_index_score_history("000300", ScoreSession(index, bars, [snapshot]))

        self.assertEqual(len(response.items), 1)
        self.assertEqual(response.items[0].date, bars[-1].trade_date)
        self.assertEqual(response.items[-1].total_score, 88)
        self.assertEqual(len(response.items[-1].factors), 1)

    def test_score_backtest_endpoint_returns_all_score_bands(self):
        index = Index(id=1, code="000300", name="沪深300", market="CN")
        bars = [
            DailyBar(
                index_id=1,
                trade_date=date(2026, 1, 1) + timedelta(days=offset),
                open=100 + offset,
                high=101 + offset,
                low=99 + offset,
                close=100 + offset,
                volume=1000,
            )
            for offset in range(21)
        ]
        snapshot = IndexScoreSnapshot(
            index_id=1,
            trade_date=bars[0].trade_date,
            total_score=85,
            action="buy",
            conclusion="强烈买入",
            factors_json="[]",
        )

        response = get_score_backtest(ScoreSession(index, bars, [snapshot]))

        self.assertEqual(response.algorithm_version, "v2")
        self.assertEqual(response.holding_days, 20)
        self.assertEqual([item.key for item in response.bands], ["0-39", "40-59", "60-79", "80-100"])
        self.assertEqual(response.bands[-1].sample_count, 1)

    def test_score_backtest_endpoint_excludes_disabled_indices(self):
        session = sessionmaker(bind=create_engine("sqlite://"))()
        Base.metadata.create_all(session.get_bind())
        enabled = Index(id=1, code="000300", name="沪深300", market="CN", enabled=True)
        disabled = Index(id=2, code="000905", name="中证500", market="CN", enabled=False)
        bars = [
            DailyBar(
                index_id=index_id,
                trade_date=date(2026, 1, 1) + timedelta(days=offset),
                open=100 + offset,
                high=101 + offset,
                low=99 + offset,
                close=100 + offset,
                volume=1000,
            )
            for index_id in (enabled.id, disabled.id)
            for offset in range(21)
        ]
        snapshots = [
            IndexScoreSnapshot(
                index_id=index_id,
                trade_date=date(2026, 1, 1),
                total_score=85,
                action="buy",
                conclusion="强烈买入",
                factors_json="[]",
            )
            for index_id in (enabled.id, disabled.id)
        ]
        session.add_all([enabled, disabled, *bars, *snapshots])
        session.commit()

        try:
            response = get_score_backtest(session)
        finally:
            session.close()

        self.assertEqual(response.bands[-1].sample_count, 1)

    def test_strategy_backtest_endpoint_returns_index_result_and_next_day_trade(self):
        index = Index(id=1, code="000300", name="沪深300", market="CN")
        bars = [
            DailyBar(
                index_id=1,
                trade_date=date(2026, 1, 1) + timedelta(days=offset),
                open=100 + offset,
                high=101 + offset,
                low=99 + offset,
                close=100 + offset,
                volume=1000,
            )
            for offset in range(3)
        ]
        snapshot = IndexScoreSnapshot(
            index_id=1,
            trade_date=bars[0].trade_date,
            total_score=85,
            action="buy",
            conclusion="强烈买入",
            factors_json="[]",
        )

        response = get_index_strategy_backtest(
            "000300",
            initial_cash=50_000,
            fee_rate=0,
            slippage_rate=0,
            session=ScoreSession(index, bars, [snapshot]),
        )

        self.assertEqual(response.code, "000300")
        self.assertEqual(response.name, "沪深300")
        self.assertEqual(response.algorithm_version, "v2")
        self.assertEqual(response.config.initial_cash, 50_000)
        self.assertEqual(response.config.rules.version, "V2")
        self.assertEqual(response.summary.trade_count, 1)
        self.assertIsNotNone(response.allocation_summary)
        self.assertEqual(response.allocation_summary.rebalance_count, 1)
        self.assertIsNotNone(response.equity_curve[-1].allocation_equity)
        self.assertEqual(response.trades[0].signal_date, bars[0].trade_date)
        self.assertEqual(response.trades[0].trade_date, bars[1].trade_date)
        self.assertEqual(response.equity_curve[-1].date, bars[-1].trade_date)

    def test_strategy_backtest_endpoint_rejects_invalid_financial_parameters(self):
        index = Index(id=1, code="000300", name="沪深300", market="CN")
        session = ScoreSession(index, [])

        for params in (
            {"initial_cash": 0},
            {"initial_cash": float("nan")},
            {"fee_rate": -0.01},
            {"fee_rate": 1},
            {"slippage_rate": float("inf")},
            {"slippage_rate": 1},
        ):
            with self.subTest(params=params), self.assertRaises(HTTPException) as context:
                get_index_strategy_backtest("000300", session=session, **params)
            self.assertEqual(context.exception.status_code, 422)

    def test_strategy_backtest_endpoint_rejects_reversed_date_range(self):
        index = Index(id=1, code="000300", name="沪深300", market="CN")

        with self.assertRaises(HTTPException) as context:
            get_index_strategy_backtest(
                "000300",
                start_date=date(2026, 1, 2),
                end_date=date(2026, 1, 1),
                session=ScoreSession(index, []),
            )

        self.assertEqual(context.exception.status_code, 422)
