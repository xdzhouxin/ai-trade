from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date
import json
from typing import Any


SCORE_BANDS = (
    ("0-39", "0–39", 0, 39),
    ("40-59", "40–59", 40, 59),
    ("60-79", "60–79", 60, 79),
    ("80-100", "80–100", 80, 100),
)
HOLDING_DAYS = 20
FACTOR_DEFINITIONS = (("trend", "趋势"), ("entry", "入场位置"), ("momentum", "动量"), ("volume", "量价"), ("risk", "风险过滤"))
REGIMES = (("MA60上方 · 低波动", True, True), ("MA60上方 · 高波动", True, False), ("MA60下方 · 低波动", False, True), ("MA60下方 · 高波动", False, False))


def _field(item: Any, name: str, default: Any = None) -> Any:
    return item.get(name, default) if isinstance(item, Mapping) else getattr(item, name, default)


def _empty_band(key: str, label: str, minimum: int, maximum: int) -> dict[str, Any]:
    return {
        "key": key,
        "label": label,
        "min_score": minimum,
        "max_score": maximum,
        "sample_count": 0,
        "average_return_5": None,
        "average_return_10": None,
        "average_return_20": None,
        "win_rate_20": None,
        "average_max_drawdown_20": None,
    }


def _band_for_score(score: int) -> str:
    for key, _, minimum, maximum in SCORE_BANDS:
        if minimum <= score <= maximum:
            return key
    raise ValueError(f"score outside supported range: {score}")


def calculate_score_backtest(snapshots: Sequence[Any], bars_by_index: Mapping[int, Sequence[Any]]) -> dict[str, Any]:
    """Aggregate forward performance for score snapshots with full 20-trading-day windows only."""
    bands = {key: _empty_band(key, label, minimum, maximum) for key, label, minimum, maximum in SCORE_BANDS}
    results: dict[str, list[tuple[float, float, float, float]]] = {key: [] for key in bands}
    eligible_dates: list[date] = []
    factor_results = {key: {"high": [], "low": []} for key, _ in FACTOR_DEFINITIONS}
    regime_results = {key: {"high": [], "other": []} for key, _, _ in REGIMES}
    indexed_bars = {
        index_id: {
            _field(bar, "trade_date"): (position, float(_field(bar, "close")))
            for position, bar in enumerate(index_bars)
        }
        for index_id, index_bars in bars_by_index.items()
    }
    close_series = {
        index_id: [float(_field(bar, "close")) for bar in index_bars]
        for index_id, index_bars in bars_by_index.items()
    }
    for snapshot in snapshots:
        index_id = _field(snapshot, "index_id")
        score_date = _field(snapshot, "trade_date")
        match = indexed_bars.get(index_id, {}).get(score_date)
        closes = close_series.get(index_id, [])
        if match is None:
            continue
        position, entry_close = match
        if entry_close <= 0 or position + HOLDING_DAYS >= len(closes):
            continue
        future_closes = closes[position + 1: position + HOLDING_DAYS + 1]
        result_5 = future_closes[4] / entry_close - 1
        result_10 = future_closes[9] / entry_close - 1
        result_20 = future_closes[19] / entry_close - 1
        drawdown = min(future_closes) / entry_close - 1
        key = _band_for_score(int(_field(snapshot, "total_score")))
        results[key].append((result_5, result_10, result_20, drawdown))
        factors = {item.get("key"): item for item in json.loads(_field(snapshot, "factors_json", "[]"))}
        for factor_key, _ in FACTOR_DEFINITIONS:
            factor = factors.get(factor_key)
            if not factor or not factor.get("max_score"):
                continue
            ratio = factor["score"] / factor["max_score"]
            if ratio >= 0.8:
                factor_results[factor_key]["high"].append(result_20)
            elif ratio < 0.4:
                factor_results[factor_key]["low"].append(result_20)
        index_bars = bars_by_index[index_id]
        if position >= 59:
            ma60 = sum(float(_field(bar, "close")) for bar in index_bars[position - 59:position + 1]) / 60
            ranges = []
            for range_position in range(position - 13, position + 1):
                bar = index_bars[range_position]
                close = float(_field(bar, "close"))
                high = float(_field(bar, "high", close) or close)
                low = float(_field(bar, "low", close) or close)
                previous_close = float(_field(index_bars[range_position - 1], "close")) if range_position else close
                ranges.append(max(high - low, abs(high - previous_close), abs(low - previous_close)))
            atr_percent = sum(ranges) / len(ranges) / entry_close * 100
            regime_key = next(label for label, above_ma60, low_volatility in REGIMES if (entry_close >= ma60) == above_ma60 and (atr_percent <= 2.5) == low_volatility)
            regime_results[regime_key]["high" if int(_field(snapshot, "total_score")) >= 80 else "other"].append(result_20)
        eligible_dates.append(score_date)
    for key, values in results.items():
        if not values:
            continue
        sample_count = len(values)
        bands[key].update({
            "sample_count": sample_count,
            "average_return_5": sum(item[0] for item in values) / sample_count,
            "average_return_10": sum(item[1] for item in values) / sample_count,
            "average_return_20": sum(item[2] for item in values) / sample_count,
            "win_rate_20": sum(item[2] > 0 for item in values) / sample_count,
            "average_max_drawdown_20": sum(item[3] for item in values) / sample_count,
        })
    factor_diagnostics = []
    for factor_key, factor_name in FACTOR_DEFINITIONS:
        high, low = factor_results[factor_key]["high"], factor_results[factor_key]["low"]
        high_average = sum(high) / len(high) if high else None
        low_average = sum(low) / len(low) if low else None
        factor_diagnostics.append({"key": factor_key, "name": factor_name, "high_sample_count": len(high), "low_sample_count": len(low), "high_average_return_20": high_average, "low_average_return_20": low_average, "return_difference_20": high_average - low_average if high_average is not None and low_average is not None else None})
    regime_diagnostics = []
    for regime_key, _, _ in REGIMES:
        high, other = regime_results[regime_key]["high"], regime_results[regime_key]["other"]
        regime_diagnostics.append({"key": regime_key, "label": regime_key, "high_score_sample_count": len(high), "other_sample_count": len(other), "high_score_average_return_20": sum(high) / len(high) if high else None, "other_average_return_20": sum(other) / len(other) if other else None, "high_score_win_rate_20": sum(value > 0 for value in high) / len(high) if high else None, "other_win_rate_20": sum(value > 0 for value in other) / len(other) if other else None})
    algorithm_version = (_field(snapshots[0], "algorithm_version", "v2") or "v2") if snapshots else "v2"
    return {
        "algorithm_version": algorithm_version,
        "holding_days": HOLDING_DAYS,
        "sample_start_date": min(eligible_dates) if eligible_dates else None,
        "sample_end_date": max(eligible_dates) if eligible_dates else None,
        "bands": [bands[key] for key, _, _, _ in SCORE_BANDS],
        "factor_diagnostics": factor_diagnostics,
        "regime_diagnostics": regime_diagnostics,
    }
