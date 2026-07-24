"""Pure, next-open execution engine for the V2 index score strategy."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date
from math import isfinite
from typing import Any


DEFAULT_INITIAL_CASH = 100_000.0
DEFAULT_FEE_RATE = 0.0003
DEFAULT_SLIPPAGE_RATE = 0.0005
BUY_SCORE = 80
SELL_SCORE = 39


def _allocation_for_score(score: int) -> float:
    if score >= 80:
        return 1.0
    if score >= 70:
        return 0.9
    if score >= 60:
        return 0.8
    if score >= 40:
        return 0.65
    return 0.5


def _field(item: Any, name: str, default: Any = None) -> Any:
    return item.get(name, default) if isinstance(item, Mapping) else getattr(item, name, default)


def _positive_number(item: Any, name: str) -> float | None:
    value = _field(item, name)
    if value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not isfinite(number):
        raise ValueError(f"{name} must be finite")
    return number if number > 0 else None


def _finite_value(value: float, label: str) -> float:
    if not isfinite(value):
        raise ValueError(f"{label} must be finite")
    return value


def _validate_bar_prices(bar: Any) -> None:
    for name in ("open", "close"):
        value = _field(bar, name)
        if value is None:
            continue
        try:
            number = float(value)
        except (TypeError, ValueError):
            continue
        _finite_value(number, name)


def _config(
    bars: Sequence[Any],
    requested_start_date: date | None,
    requested_end_date: date | None,
    initial_cash: float,
    fee_rate: float,
    slippage_rate: float,
) -> dict[str, Any]:
    return {
        "start_date": _field(bars[0], "trade_date") if bars else None,
        "end_date": _field(bars[-1], "trade_date") if bars else None,
        "requested_start_date": requested_start_date,
        "requested_end_date": requested_end_date,
        "initial_cash": initial_cash,
        "fee_rate": fee_rate,
        "slippage_rate": slippage_rate,
        "rules": {
            "version": "V2",
            "buy_score_gte": BUY_SCORE,
            "sell_score_lte": SELL_SCORE,
            "execution": "next_trading_day_open",
            "position": "long_only",
            "final_valuation": "last_close",
        },
    }


def _drawdown(points: Sequence[float]) -> float | None:
    if not points:
        return None
    peak = points[0]
    maximum_drawdown = 0.0
    for equity in points:
        peak = max(peak, _finite_value(equity, "equity"))
        if peak:
            drawdown = _finite_value(equity / peak - 1, "drawdown")
            maximum_drawdown = min(maximum_drawdown, drawdown)
    return maximum_drawdown


def _annualized_return(total_return: float, first_date: date, last_date: date) -> float | None:
    calendar_days = (last_date - first_date).days
    if calendar_days <= 0:
        return None
    base = _finite_value(1 + total_return, "annualized return base")
    try:
        return _finite_value(base ** (365 / calendar_days) - 1, "annualized return")
    except OverflowError as error:
        raise ValueError("annualized return must be finite") from error


def _unavailable_result(config: dict[str, Any], message: str) -> dict[str, Any]:
    return {
        "config": config,
        "summary": {
            "ending_equity": None,
            "total_return": None,
            "annualized_return": None,
            "max_drawdown": None,
            "trade_count": 0,
            "win_rate": None,
            "average_holding_days": None,
        },
        "allocation_summary": None,
        "benchmark": None,
        "equity_curve": [],
        "trades": [],
        "message": message,
    }


def calculate_strategy_backtest(
    snapshots: Sequence[Any],
    bars: Sequence[Any],
    *,
    start_date: date | None = None,
    end_date: date | None = None,
    initial_cash: float = DEFAULT_INITIAL_CASH,
    fee_rate: float = DEFAULT_FEE_RATE,
    slippage_rate: float = DEFAULT_SLIPPAGE_RATE,
) -> dict[str, Any]:
    """Backtest score signals without look-ahead using next trading day's open.

    Both ORM-shaped objects and mappings are accepted so callers can use the
    function without a database session. ``trade_count`` counts buy and sell
    transaction legs; win rate and average holding days use completed sells
    only, so both are ``None`` while a position remains open.
    """
    try:
        initial_cash = float(initial_cash)
        fee_rate = float(fee_rate)
        slippage_rate = float(slippage_rate)
    except (TypeError, ValueError) as error:
        raise ValueError("initial_cash, fee_rate, and slippage_rate must be finite numbers") from error
    if not all(isfinite(value) for value in (initial_cash, fee_rate, slippage_rate)):
        raise ValueError("initial_cash, fee_rate, and slippage_rate must be finite numbers")
    if initial_cash <= 0:
        raise ValueError("initial_cash must be positive")
    if not 0 <= fee_rate < 1 or not 0 <= slippage_rate < 1:
        raise ValueError("fee_rate and slippage_rate must be in [0, 1)")

    for bar in bars:
        _validate_bar_prices(bar)
    effective_bars = [
        bar for bar in bars
        if _field(bar, "trade_date") is not None
        and (start_date is None or _field(bar, "trade_date") >= start_date)
        and (end_date is None or _field(bar, "trade_date") <= end_date)
    ]
    effective_bars.sort(key=lambda bar: _field(bar, "trade_date"))
    if any(
        _field(previous, "trade_date") == _field(current, "trade_date")
        for previous, current in zip(effective_bars, effective_bars[1:])
    ):
        raise ValueError("duplicate trade_date in bars")
    config = _config(effective_bars, start_date, end_date, initial_cash, fee_rate, slippage_rate)
    if not effective_bars or not any(_positive_number(bar, "close") is not None for bar in effective_bars):
        return _unavailable_result(config, "没有有效交易日可回测")
    if len(effective_bars) < 2:
        return _unavailable_result(config, "回测区间不足两个交易日，无法形成次日开盘成交")
    executable_pairs = [
        next_bar for current_bar, next_bar in zip(effective_bars, effective_bars[1:])
        if _positive_number(current_bar, "close") is not None
        and _positive_number(next_bar, "open") is not None
        and _positive_number(next_bar, "close") is not None
    ]
    if not executable_pairs:
        invalid_next_day = next(
            (bar for bar in effective_bars[1:] if _positive_number(bar, "open") is None or _positive_number(bar, "close") is None),
            effective_bars[1],
        )
        return _unavailable_result(
            config,
            f"{_field(invalid_next_day, 'trade_date')} 缺少可估值的次日开盘数据，无法形成成交",
        )

    valid_dates = {_field(bar, "trade_date") for bar in effective_bars}
    score_by_date: dict[date, int] = {}
    for item in snapshots:
        signal_date = _field(item, "trade_date")
        if signal_date not in valid_dates:
            continue
        try:
            score = int(_field(item, "total_score"))
        except (TypeError, ValueError):
            continue
        if 0 <= score <= 100:
            score_by_date[signal_date] = score
    if not score_by_date:
        return _unavailable_result(config, "回测区间内没有有效评分信号")

    benchmark_start = next(
        ((position, _positive_number(bar, "open")) for position, bar in enumerate(effective_bars) if _positive_number(bar, "open") is not None),
        None,
    )
    benchmark_start_position, benchmark_open = benchmark_start if benchmark_start is not None else (None, None)
    benchmark_units = _finite_value(initial_cash / benchmark_open, "benchmark units") if benchmark_open is not None else None
    benchmark_equities: list[float] = []
    cash = initial_cash
    units = 0.0
    allocation_cash = initial_cash
    allocation_units = 0.0
    allocation_rebalance_count = 0
    allocation_exposures: list[float] = []
    allocation_equities: list[float] = []
    entry_cost: float | None = None
    entry_bar_position: int | None = None
    pending_signal: tuple[date, int] | None = None
    trades: list[dict[str, Any]] = []
    equity_curve: list[dict[str, Any]] = []
    completed_holding_days: list[int] = []
    realized_returns: list[float] = []
    messages: list[str] = []

    for position, bar in enumerate(effective_bars):
        trade_date = _field(bar, "trade_date")
        open_price = _positive_number(bar, "open")
        close_price = _positive_number(bar, "close")

        if pending_signal is not None:
            signal_date, score = pending_signal
            if open_price is None or close_price is None:
                messages.append(f"{trade_date} 缺少可估值的开盘或收盘价，无法执行 {signal_date} 的评分信号")
            elif score >= BUY_SCORE and units == 0:
                execution_price = _finite_value(open_price * (1 + slippage_rate), "buy execution price")
                cost_per_unit = _finite_value(execution_price * (1 + fee_rate), "buy cost per unit")
                units = _finite_value(cash / cost_per_unit, "units")
                entry_cost = cash
                cash = 0.0
                entry_bar_position = position
                trades.append({
                    "side": "buy",
                    "signal_date": signal_date,
                    "trade_date": trade_date,
                    "score": score,
                    "price": execution_price,
                    "units": units,
                    "cash_after": cash,
                    "holding_days": None,
                    "realized_return": None,
                })
            elif score <= SELL_SCORE and units > 0:
                execution_price = _finite_value(open_price * (1 - slippage_rate), "sell execution price")
                gross_proceeds = _finite_value(units * execution_price, "gross proceeds")
                cash = _finite_value(gross_proceeds * (1 - fee_rate), "cash")
                holding_days = position - entry_bar_position if entry_bar_position is not None else None
                realized_return = _finite_value(cash / entry_cost - 1, "realized return") if entry_cost else None
                trades.append({
                    "side": "sell",
                    "signal_date": signal_date,
                    "trade_date": trade_date,
                    "score": score,
                    "price": execution_price,
                    "units": units,
                    "cash_after": cash,
                    "holding_days": holding_days,
                    "realized_return": realized_return,
                })
                if holding_days is not None:
                    completed_holding_days.append(holding_days)
                if realized_return is not None:
                    realized_returns.append(realized_return)
                units = 0.0
                entry_cost = None
                entry_bar_position = None

            if open_price is not None and close_price is not None:
                target_ratio = _allocation_for_score(score)
                allocation_open_equity = _finite_value(allocation_cash + allocation_units * open_price, "allocation open equity")
                current_position_value = _finite_value(allocation_units * open_price, "allocation position value")
                target_position_value = _finite_value(allocation_open_equity * target_ratio, "allocation target value")
                position_gap = _finite_value(target_position_value - current_position_value, "allocation position gap")
                if position_gap > max(allocation_open_equity * 0.02, 1e-9):
                    execution_price = _finite_value(open_price * (1 + slippage_rate), "allocation buy execution price")
                    cost_per_unit = _finite_value(execution_price * (1 + fee_rate), "allocation buy cost per unit")
                    buy_units = min(_finite_value(position_gap / cost_per_unit, "allocation buy units"), _finite_value(allocation_cash / cost_per_unit, "allocation affordable units"))
                    if buy_units > 0:
                        allocation_units = _finite_value(allocation_units + buy_units, "allocation units")
                        allocation_cash = _finite_value(allocation_cash - buy_units * cost_per_unit, "allocation cash")
                        allocation_rebalance_count += 1
                elif position_gap < -max(allocation_open_equity * 0.02, 1e-9):
                    execution_price = _finite_value(open_price * (1 - slippage_rate), "allocation sell execution price")
                    sell_units = min(allocation_units, _finite_value(abs(position_gap) / execution_price, "allocation sell units"))
                    if sell_units > 0:
                        gross_proceeds = _finite_value(sell_units * execution_price, "allocation gross proceeds")
                        allocation_cash = _finite_value(allocation_cash + gross_proceeds * (1 - fee_rate), "allocation cash")
                        allocation_units = _finite_value(allocation_units - sell_units, "allocation units")
                        allocation_rebalance_count += 1
            pending_signal = None

        if close_price is not None:
            benchmark_equity = (
                _finite_value(benchmark_units * close_price, "benchmark equity")
                if benchmark_units is not None and benchmark_start_position is not None and position >= benchmark_start_position
                else None
            )
            if benchmark_equity is not None:
                benchmark_equities.append(benchmark_equity)
            equity_curve.append({
                "date": trade_date,
                "equity": _finite_value(cash + units * close_price, "equity"),
                "allocation_equity": _finite_value(allocation_cash + allocation_units * close_price, "allocation equity"),
                "allocation_position_ratio": _finite_value(
                    allocation_units * close_price / (allocation_cash + allocation_units * close_price),
                    "allocation position ratio",
                ) if allocation_cash + allocation_units * close_price else None,
                "benchmark_equity": benchmark_equity,
                "positioned": units > 0,
            })
            allocation_equities.append(equity_curve[-1]["allocation_equity"])
            allocation_exposures.append(equity_curve[-1]["allocation_position_ratio"] or 0.0)
        else:
            messages.append(f"{trade_date} 缺少有效收盘价，无法估值")

        score = score_by_date.get(trade_date)
        if score is None or close_price is None:
            continue
        if position == len(effective_bars) - 1:
            if score >= BUY_SCORE or score <= SELL_SCORE:
                messages.append("最后一个评分信号没有下一交易日开盘价，未生成成交")
        else:
            pending_signal = (trade_date, score)

    ending_equity = equity_curve[-1]["equity"]
    total_return = _finite_value(ending_equity / initial_cash - 1, "total return")
    summary = {
        "ending_equity": ending_equity,
        "total_return": total_return,
        "annualized_return": _annualized_return(total_return, config["start_date"], config["end_date"]),
        "max_drawdown": _drawdown([point["equity"] for point in equity_curve]),
        "trade_count": len(trades),
        "win_rate": sum(value > 0 for value in realized_returns) / len(realized_returns) if realized_returns else None,
        "average_holding_days": sum(completed_holding_days) / len(completed_holding_days) if completed_holding_days else None,
    }
    allocation_total_return = _finite_value(allocation_equities[-1] / initial_cash - 1, "allocation total return")
    allocation_summary = {
        "ending_equity": allocation_equities[-1],
        "total_return": allocation_total_return,
        "annualized_return": _annualized_return(allocation_total_return, config["start_date"], config["end_date"]),
        "max_drawdown": _drawdown(allocation_equities),
        "rebalance_count": allocation_rebalance_count,
        "average_exposure": sum(allocation_exposures) / len(allocation_exposures) if allocation_exposures else None,
    }
    benchmark = None
    if benchmark_units is not None:
        benchmark_total_return = _finite_value(benchmark_equities[-1] / initial_cash - 1, "benchmark total return")
        benchmark = {
            "ending_equity": benchmark_equities[-1],
            "total_return": benchmark_total_return,
            "annualized_return": _annualized_return(
                benchmark_total_return,
                _field(effective_bars[benchmark_start_position], "trade_date"),
                config["end_date"],
            ),
            "max_drawdown": _drawdown(benchmark_equities),
        }
    return {
        "config": config,
        "summary": summary,
        "allocation_summary": allocation_summary,
        "benchmark": benchmark,
        "equity_curve": equity_curve,
        "trades": trades,
        "message": "；".join(dict.fromkeys(messages)) if messages else None,
    }
