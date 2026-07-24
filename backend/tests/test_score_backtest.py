import unittest
import json
from datetime import date, timedelta
from types import SimpleNamespace

from app.score_backtest import calculate_score_backtest


def bars_for(closes, index_id):
    return [
        SimpleNamespace(index_id=index_id, trade_date=date(2026, 1, 1) + timedelta(days=offset), close=close)
        for offset, close in enumerate(closes)
    ]


class ScoreBacktestTests(unittest.TestCase):
    def test_groups_complete_future_windows_without_lookahead(self):
        first_index_bars = bars_for(
            [100, 90, 95, 98, 102, 105, 106, 107, 108, 109, 110, 112, 113, 114, 115, 116, 117, 118, 119, 119, 120, 121],
            1,
        )
        second_index_bars = bars_for([100 + offset for offset in range(22)], 2)
        snapshots = [
            SimpleNamespace(index_id=1, trade_date=first_index_bars[0].trade_date, total_score=85, factors_json=json.dumps([{"key": "trend", "name": "趋势", "score": 35, "max_score": 35, "detail": "多头"}])),
            SimpleNamespace(index_id=2, trade_date=second_index_bars[0].trade_date, total_score=35, factors_json=json.dumps([{"key": "trend", "name": "趋势", "score": 0, "max_score": 35, "detail": "空头"}])),
            SimpleNamespace(index_id=1, trade_date=first_index_bars[10].trade_date, total_score=85, factors_json="[]"),
        ]

        result = calculate_score_backtest(snapshots, {1: first_index_bars, 2: second_index_bars})

        high = next(item for item in result["bands"] if item["key"] == "80-100")
        low = next(item for item in result["bands"] if item["key"] == "0-39")
        self.assertEqual(result["algorithm_version"], "v2")
        self.assertEqual(result["holding_days"], 20)
        self.assertEqual(high["sample_count"], 1)
        self.assertAlmostEqual(high["average_return_5"], 0.05)
        self.assertAlmostEqual(high["average_return_10"], 0.10)
        self.assertAlmostEqual(high["average_return_20"], 0.20)
        self.assertEqual(high["win_rate_20"], 1.0)
        self.assertAlmostEqual(high["average_max_drawdown_20"], -0.10)
        self.assertEqual(low["sample_count"], 1)
        trend = next(item for item in result["factor_diagnostics"] if item["key"] == "trend")
        self.assertEqual(trend["high_sample_count"], 1)
        self.assertEqual(trend["low_sample_count"], 1)
        self.assertEqual(len(result["regime_diagnostics"]), 4)
        self.assertEqual(result["sample_start_date"], date(2026, 1, 1))
        self.assertEqual(result["sample_end_date"], date(2026, 1, 1))
