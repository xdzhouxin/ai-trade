import unittest
from datetime import date, timedelta
from types import SimpleNamespace

from app.strategy_backtest import calculate_strategy_backtest


def bars(*prices):
    """Create consecutive DailyBar-shaped test objects from (open, close) pairs."""
    return [
        SimpleNamespace(
            trade_date=date(2026, 1, 5) + timedelta(days=offset),
            open=open_price,
            close=close_price,
        )
        for offset, (open_price, close_price) in enumerate(prices)
    ]


def snapshot(trade_date, total_score, *, as_dict=False):
    values = {"trade_date": trade_date, "total_score": total_score}
    return values if as_dict else SimpleNamespace(**values)


class StrategyBacktestTests(unittest.TestCase):
    def test_buy_signal_executes_at_next_trading_day_open(self):
        daily_bars = bars((100, 100), (101, 102), (103, 104))

        result = calculate_strategy_backtest(
            [snapshot(daily_bars[0].trade_date, 85)], daily_bars,
            initial_cash=100_000, fee_rate=0, slippage_rate=0,
        )

        trade = result["trades"][0]
        self.assertEqual(trade["side"], "buy")
        self.assertEqual(trade["signal_date"], daily_bars[0].trade_date)
        self.assertEqual(trade["trade_date"], daily_bars[1].trade_date)
        self.assertEqual(trade["price"], 101)

    def test_allocation_strategy_keeps_partial_exposure_on_low_scores(self):
        daily_bars = bars((100, 100), (100, 110), (110, 120))

        result = calculate_strategy_backtest(
            [snapshot(daily_bars[0].trade_date, 20)], daily_bars,
            initial_cash=100_000, fee_rate=0, slippage_rate=0,
        )

        self.assertEqual(result["trades"], [])
        self.assertAlmostEqual(result["summary"]["total_return"], 0)
        self.assertGreater(result["allocation_summary"]["total_return"], 0)
        self.assertEqual(result["allocation_summary"]["rebalance_count"], 1)
        self.assertGreater(result["equity_curve"][1]["allocation_position_ratio"], 0.5)
        self.assertLess(result["equity_curve"][1]["allocation_position_ratio"], 0.55)

    def test_opposite_signal_trades_once_and_repeated_same_side_signals_are_ignored(self):
        daily_bars = bars((100, 100), (100, 100), (100, 100), (110, 110), (110, 110), (110, 110))
        snapshots = [
            snapshot(daily_bars[0].trade_date, 80, as_dict=True),
            snapshot(daily_bars[1].trade_date, 90),
            snapshot(daily_bars[2].trade_date, 39),
            snapshot(daily_bars[3].trade_date, 20),
        ]

        result = calculate_strategy_backtest(snapshots, daily_bars, initial_cash=100_000, fee_rate=0, slippage_rate=0)

        self.assertEqual([trade["side"] for trade in result["trades"]], ["buy", "sell"])
        self.assertEqual([trade["trade_date"] for trade in result["trades"]], [daily_bars[1].trade_date, daily_bars[3].trade_date])
        self.assertEqual(result["summary"]["trade_count"], 2)
        self.assertEqual(result["trades"][1]["holding_days"], 2)
        self.assertAlmostEqual(result["trades"][1]["realized_return"], 0.10)

    def test_fees_and_slippage_reduce_end_equity(self):
        daily_bars = bars((100, 100), (100, 110))

        without_cost = calculate_strategy_backtest(
            [snapshot(daily_bars[0].trade_date, 80)], daily_bars,
            initial_cash=100_000, fee_rate=0, slippage_rate=0,
        )
        with_cost = calculate_strategy_backtest(
            [snapshot(daily_bars[0].trade_date, 80)], daily_bars,
            initial_cash=100_000, fee_rate=0.0003, slippage_rate=0.0005,
        )

        expected_units = 100_000 / (100 * 1.0005 * 1.0003)
        self.assertAlmostEqual(with_cost["trades"][0]["price"], 100.05)
        self.assertAlmostEqual(with_cost["trades"][0]["units"], expected_units)
        self.assertAlmostEqual(without_cost["summary"]["ending_equity"], 110_000)
        self.assertLess(with_cost["summary"]["ending_equity"], without_cost["summary"]["ending_equity"])

    def test_last_day_buy_signal_does_not_create_a_fictitious_trade(self):
        daily_bars = bars((100, 100), (101, 102))

        result = calculate_strategy_backtest([snapshot(daily_bars[-1].trade_date, 85)], daily_bars)

        self.assertEqual(result["trades"], [])
        self.assertIsNotNone(result["message"])
        self.assertIn("下一交易日", result["message"])

    def test_open_position_is_valued_at_final_close_without_forced_sale(self):
        daily_bars = bars((100, 100), (100, 110))

        result = calculate_strategy_backtest(
            [snapshot(daily_bars[0].trade_date, 80)], daily_bars,
            initial_cash=100_000, fee_rate=0, slippage_rate=0,
        )

        self.assertEqual([trade["side"] for trade in result["trades"]], ["buy"])
        self.assertTrue(result["equity_curve"][-1]["positioned"])
        self.assertAlmostEqual(result["summary"]["ending_equity"], 110_000)
        self.assertAlmostEqual(result["summary"]["total_return"], 0.10)
        self.assertIsNone(result["trades"][0]["realized_return"])

    def test_date_range_filters_bars_and_scores_before_matching_next_day(self):
        daily_bars = bars((100, 100), (101, 101), (102, 103), (104, 105))
        snapshots = [
            snapshot(daily_bars[0].trade_date, 85),
            snapshot(daily_bars[1].trade_date, 85),
        ]

        result = calculate_strategy_backtest(
            snapshots, daily_bars, start_date=daily_bars[1].trade_date, end_date=daily_bars[-1].trade_date,
            initial_cash=100_000, fee_rate=0, slippage_rate=0,
        )

        self.assertEqual([point["date"] for point in result["equity_curve"]], [bar.trade_date for bar in daily_bars[1:]])
        self.assertEqual(result["trades"][0]["signal_date"], daily_bars[1].trade_date)
        self.assertEqual(result["trades"][0]["trade_date"], daily_bars[2].trade_date)
        self.assertEqual(result["config"]["start_date"], daily_bars[1].trade_date)
        self.assertEqual(result["config"]["end_date"], daily_bars[-1].trade_date)

    def test_max_drawdown_uses_mark_to_market_equity_curve(self):
        daily_bars = bars((100, 100), (100, 120), (90, 90), (110, 110))

        result = calculate_strategy_backtest(
            [snapshot(daily_bars[0].trade_date, 85)], daily_bars,
            initial_cash=100_000, fee_rate=0, slippage_rate=0,
        )

        self.assertAlmostEqual(result["summary"]["max_drawdown"], -0.25)

    def test_benchmark_buys_at_first_effective_open_and_marks_to_final_close(self):
        daily_bars = bars((100, 100), (100, 110), (110, 110))

        result = calculate_strategy_backtest(
            [snapshot(daily_bars[0].trade_date, 85)], daily_bars,
            initial_cash=100_000, fee_rate=0, slippage_rate=0,
        )

        self.assertAlmostEqual(result["benchmark"]["total_return"], 0.10)
        self.assertAlmostEqual(result["benchmark"]["max_drawdown"], 0)
        self.assertAlmostEqual(result["equity_curve"][1]["benchmark_equity"], 110_000)

    def test_no_effective_trading_day_returns_message_and_null_metrics(self):
        result = calculate_strategy_backtest([], [])

        self.assertIsNotNone(result["message"])
        self.assertEqual(result["equity_curve"], [])
        self.assertEqual(result["trades"], [])
        self.assertIsNone(result["summary"]["ending_equity"])
        self.assertIsNone(result["benchmark"])

    def test_single_day_range_reports_insufficient_next_open_data_without_a_return(self):
        daily_bars = bars((100, 110))

        result = calculate_strategy_backtest([], daily_bars)

        self.assertIsNotNone(result["message"])
        self.assertIn("次日开盘", result["message"])
        self.assertIsNone(result["summary"]["ending_equity"])
        self.assertIsNone(result["summary"]["total_return"])
        self.assertIsNone(result["benchmark"])

    def test_missing_next_day_close_does_not_defer_signal_to_later_bar(self):
        first_day = date(2026, 1, 5)
        daily_bars = [
            SimpleNamespace(trade_date=first_day, open=100, close=100),
            SimpleNamespace(trade_date=first_day + timedelta(days=1), open=101, close=None),
            SimpleNamespace(trade_date=first_day + timedelta(days=2), open=102, close=103),
        ]

        result = calculate_strategy_backtest(
            [snapshot(first_day, 80)], daily_bars,
            initial_cash=100_000, fee_rate=0, slippage_rate=0,
        )

        self.assertEqual(result["trades"], [])
        self.assertIsNotNone(result["message"])
        self.assertIn(str(first_day + timedelta(days=1)), result["message"])

    def test_no_valid_score_signal_returns_message_and_null_strategy_result(self):
        daily_bars = bars((100, 100), (101, 102), (103, 104))

        result = calculate_strategy_backtest([], daily_bars)

        self.assertIsNotNone(result["message"])
        self.assertIn("评分信号", result["message"])
        self.assertIsNone(result["summary"]["ending_equity"])
        self.assertIsNone(result["summary"]["total_return"])
        self.assertIsNone(result["benchmark"])

    def test_benchmark_starts_at_first_available_open_in_range(self):
        first_day = date(2026, 1, 5)
        daily_bars = [
            {"trade_date": first_day, "open": None, "close": 100},
            {"trade_date": first_day + timedelta(days=1), "open": 100, "close": 105},
            {"trade_date": first_day + timedelta(days=2), "open": 110, "close": 110},
        ]

        result = calculate_strategy_backtest(
            [snapshot(first_day, 80)], daily_bars,
            initial_cash=100_000, fee_rate=0, slippage_rate=0,
        )

        self.assertIsNone(result["equity_curve"][0]["benchmark_equity"])
        self.assertAlmostEqual(result["equity_curve"][1]["benchmark_equity"], 105_000)
        self.assertAlmostEqual(result["benchmark"]["ending_equity"], 110_000)
        self.assertAlmostEqual(result["benchmark"]["total_return"], 0.10)

    def test_rejects_nonfinite_and_out_of_range_cost_parameters(self):
        daily_bars = bars((100, 100), (101, 102))
        invalid_configs = [
            {"initial_cash": float("nan")},
            {"initial_cash": float("inf")},
            {"initial_cash": 0},
            {"fee_rate": float("nan")},
            {"fee_rate": float("inf")},
            {"fee_rate": -0.0001},
            {"fee_rate": 1},
            {"slippage_rate": float("nan")},
            {"slippage_rate": float("-inf")},
            {"slippage_rate": -0.0001},
            {"slippage_rate": 1},
        ]

        for config in invalid_configs:
            with self.subTest(config=config):
                with self.assertRaises(ValueError):
                    calculate_strategy_backtest([snapshot(daily_bars[0].trade_date, 80)], daily_bars, **config)

    def test_rejects_nonfinite_open_or_close_prices(self):
        first_day = date(2026, 1, 5)
        invalid_open_bars = [
            {"trade_date": first_day, "open": 100, "close": 100},
            {"trade_date": first_day + timedelta(days=1), "open": float("inf"), "close": 102},
        ]
        invalid_close_bars = [
            {"trade_date": first_day, "open": 100, "close": 100},
            {"trade_date": first_day + timedelta(days=1), "open": 101, "close": float("nan")},
        ]

        for daily_bars in (invalid_open_bars, invalid_close_bars):
            with self.subTest(daily_bars=daily_bars):
                with self.assertRaises(ValueError):
                    calculate_strategy_backtest([snapshot(first_day, 80)], daily_bars)

    def test_rejects_duplicate_trade_dates_instead_of_using_same_day_as_next_open(self):
        first_day = date(2026, 1, 5)
        daily_bars = [
            {"trade_date": first_day, "open": 100, "close": 100},
            {"trade_date": first_day, "open": 101, "close": 101},
            {"trade_date": first_day + timedelta(days=1), "open": 102, "close": 103},
        ]

        with self.assertRaisesRegex(ValueError, "duplicate trade_date"):
            calculate_strategy_backtest([snapshot(first_day, 80)], daily_bars)

    def test_rejects_nonfinite_price_on_single_bar_even_when_no_trade_is_possible(self):
        daily_bars = [{"trade_date": date(2026, 1, 5), "open": float("nan"), "close": 100}]

        with self.assertRaises(ValueError):
            calculate_strategy_backtest([], daily_bars)

    def test_rejects_nonfinite_price_outside_requested_date_range(self):
        first_day = date(2026, 1, 5)
        daily_bars = [
            {"trade_date": first_day, "open": 100, "close": 100},
            {"trade_date": first_day + timedelta(days=1), "open": 101, "close": 102},
            {"trade_date": first_day + timedelta(days=2), "open": float("nan"), "close": 103},
        ]

        with self.assertRaises(ValueError):
            calculate_strategy_backtest(
                [snapshot(first_day, 80)], daily_bars,
                start_date=first_day, end_date=first_day + timedelta(days=1),
            )

    def test_rejects_finite_inputs_when_units_or_annualization_overflow(self):
        first_day = date(2026, 1, 5)
        unit_overflow_bars = [
            {"trade_date": first_day, "open": 1e-308, "close": 1e-308},
            {"trade_date": first_day + timedelta(days=1), "open": 1e-308, "close": 1},
        ]
        annualization_overflow_bars = [
            {"trade_date": first_day, "open": 1, "close": 1},
            {"trade_date": first_day + timedelta(days=1), "open": 1, "close": 1e300},
        ]

        with self.assertRaises(ValueError):
            calculate_strategy_backtest([snapshot(first_day, 80)], unit_overflow_bars, initial_cash=1e308, fee_rate=0, slippage_rate=0)
        with self.assertRaises(ValueError):
            calculate_strategy_backtest([snapshot(first_day, 80)], annualization_overflow_bars, initial_cash=1, fee_rate=0, slippage_rate=0)


if __name__ == "__main__":
    unittest.main()
