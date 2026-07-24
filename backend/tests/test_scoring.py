import unittest

from app.scoring import calculate_index_score, calculate_score_history, decision_for_score


def bars_with_rising_trend():
    return [
        {
            "date": f"2026-01-{day:02d}",
            "open": 100 + day * 0.4,
            "high": 101 + day * 0.4,
            "low": 99 + day * 0.4,
            "close": 100 + day * 0.4,
            "volume": 1000,
        }
        for day in range(1, 81)
    ]


def bars_with_bearish_structure():
    closes = [100 + day for day in range(60)] + [160 - day * 2 for day in range(1, 31)]
    return [
        {
            "date": f"2026-02-{day:02d}",
            "open": close + 1,
            "high": close + 2,
            "low": close - 2,
            "close": close,
            "volume": 1000,
        }
        for day, close in enumerate(closes, start=1)
    ]


class IndexScoringTests(unittest.TestCase):
    def test_score_returns_v2_weighted_factors_and_their_sum(self):
        result = calculate_index_score(bars_with_rising_trend())

        self.assertTrue(result["available"])
        self.assertEqual(
            [(item["key"], item["max_score"]) for item in result["factors"]],
            [
                ("trend", 35),
                ("entry", 20),
                ("momentum", 20),
                ("volume", 10),
                ("risk", 15),
            ],
        )
        self.assertEqual(result["total_score"], sum(item["score"] for item in result["factors"]))

    def test_trend_requires_rising_ma60_for_full_score(self):
        result = calculate_index_score(bars_with_rising_trend())

        trend = next(item for item in result["factors"] if item["key"] == "trend")
        self.assertEqual(trend["score"], 35)

    def test_score_requires_ma60_context(self):
        result = calculate_index_score(bars_with_rising_trend()[:59])

        self.assertFalse(result["available"])
        self.assertEqual(result["total_score"], None)

    def test_score_history_uses_each_day_and_never_future_bars(self):
        history = calculate_score_history(bars_with_rising_trend())

        self.assertEqual(len(history), 21)
        self.assertEqual(history[0]["date"], "2026-01-60")
        self.assertEqual(history[-1]["date"], "2026-01-80")
        self.assertTrue(all(item["available"] for item in history))
        self.assertTrue(all(len(item["factors"]) == 5 for item in history))

    def test_bearish_structure_cannot_produce_a_buy_signal(self):
        result = calculate_index_score(bars_with_bearish_structure())

        self.assertTrue(result["available"])
        self.assertLessEqual(result["total_score"], 39)
        self.assertIn(result["action"], {"reduce", "sell"})

    def test_score_band_maps_to_the_agreed_operation(self):
        self.assertEqual(decision_for_score(80), ("buy", "强烈买入"))
        self.assertEqual(decision_for_score(60), ("buy", "买入"))
        self.assertEqual(decision_for_score(40), ("watch", "观望"))
        self.assertEqual(decision_for_score(20), ("reduce", "减仓"))
        self.assertEqual(decision_for_score(19), ("sell", "卖出"))
