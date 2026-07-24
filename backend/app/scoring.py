from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any, Optional

from app.indicators import macd


MINIMUM_BAR_COUNT = 60
DEFAULT_ALGORITHM_VERSION = "v2"
SUPPORTED_ALGORITHM_VERSIONS = ("v2", "v3")
SCORE_ALGORITHM_MODELS = (
    {
        "version": "v2",
        "label": "V2",
        "description": "原五因子评分",
        "is_default": True,
    },
    {
        "version": "v3",
        "label": "V3",
        "description": "趋势增强仓位版",
        "is_default": False,
    },
)


def _field(bar: Any, name: str, default: Any = None) -> Any:
    return bar.get(name, default) if isinstance(bar, Mapping) else getattr(bar, name, default)


def _number(bar: Any, name: str, default: Optional[float] = None) -> Optional[float]:
    value = _field(bar, name, default)
    return float(value) if value is not None else None


def _moving_average(values: Sequence[float], period: int) -> list[Optional[float]]:
    result: list[Optional[float]] = [None] * len(values)
    if len(values) < period:
        return result
    rolling_total = sum(values[:period])
    result[period - 1] = rolling_total / period
    for index in range(period, len(values)):
        rolling_total += values[index] - values[index - period]
        result[index] = rolling_total / period
    return result


def _factor(key: str, name: str, score: int, max_score: int, detail: str) -> dict[str, Any]:
    return {"key": key, "name": name, "score": score, "max_score": max_score, "detail": detail}


def decision_for_score(score: int) -> tuple[str, str]:
    if score >= 80:
        return "buy", "强烈买入"
    if score >= 60:
        return "buy", "买入"
    if score >= 40:
        return "watch", "观望"
    if score >= 20:
        return "reduce", "减仓"
    return "sell", "卖出"


def _atr_percentage(closes: Sequence[float], highs: Sequence[float], lows: Sequence[float], period: int = 14) -> float:
    true_ranges: list[float] = []
    for index, close in enumerate(closes):
        high, low = highs[index], lows[index]
        if index == 0:
            true_ranges.append(high - low)
        else:
            previous_close = closes[index - 1]
            true_ranges.append(max(high - low, abs(high - previous_close), abs(low - previous_close)))
    average_range = sum(true_ranges[-period:]) / min(period, len(true_ranges))
    return average_range / closes[-1] * 100 if closes[-1] else 0.0


def _score_trend(
    ma5: float,
    ma10: float,
    ma20: float,
    ma60: float,
    previous_ma20: Optional[float],
    previous_ma60: Optional[float],
) -> tuple[int, str]:
    ma20_rising = previous_ma20 is not None and ma20 > previous_ma20
    ma60_rising = previous_ma60 is not None and ma60 > previous_ma60
    if ma5 > ma10 > ma20:
        if ma20 > ma60 and ma20_rising and ma60_rising:
            return 35, "多头排列，MA20/MA60 同步上行"
        if ma20 > ma60:
            return 31, "多头排列，站上 MA60"
        return 24, "短期多头，但仍受 MA60 压制"
    if ma5 > ma10 and ma10 >= ma20:
        return (20, "短期转强，MA20/MA60 向上") if ma20_rising and ma60_rising else (16, "短期转强，趋势待确认")
    if ma5 <= ma10 <= ma20:
        return (2, "空头排列，MA20/MA60 下行") if not ma20_rising and not ma60_rising else (5, "空头排列，趋势偏弱")
    if ma5 < ma10:
        return 8, "短期均线偏空"
    return 12, "均线缠绕，趋势不明"


def _score_entry(close: float, ma5: float, ma10: float, atr_percentage: float) -> tuple[int, str]:
    bias = (close - ma5) / ma5 * 100 if ma5 else 0.0
    support_range = max(1.2, min(3.0, atr_percentage * 0.75)) / 100
    near_ma5 = close >= ma5 and abs(close - ma5) / ma5 <= support_range
    near_ma10 = close >= ma10 and abs(close - ma10) / ma10 <= support_range
    if -2 < bias < 2 and near_ma5 and near_ma10:
        return 20, f"贴近 MA5（{bias:.1f}%），MA5/MA10 支撑有效"
    if -2 < bias < 2 and near_ma5:
        return 17, f"贴近 MA5（{bias:.1f}%），获得 MA5 支撑"
    if -2 < bias < 2:
        return 14, f"乖离率适中（{bias:.1f}%），支撑待确认"
    if 2 <= bias < 5:
        return 10, f"高于 MA5（{bias:.1f}%），仅适合小仓位"
    if bias >= 5:
        return 3, f"偏离 MA5 过高（{bias:.1f}%），不追高"
    if bias >= -5:
        return 8, f"回踩 MA5 下方（{bias:.1f}%），等待止跌"
    return 4, f"低于 MA5 过多（{bias:.1f}%），不接下跌"


def _macd_state(closes: Sequence[float]) -> tuple[int, str, bool]:
    values = macd(closes)
    previous, current = values[-2], values[-1]
    previous_gap = previous["dif"] - previous["dea"]
    current_gap = current["dif"] - current["dea"]
    golden_cross = previous_gap <= 0 < current_gap
    death_cross = previous_gap >= 0 > current_gap
    crossing_up = previous["dif"] <= 0 < current["dif"]
    crossing_down = previous["dif"] >= 0 > current["dif"]
    if golden_cross and current["dif"] > 0:
        return 13, "MACD 零轴上金叉", False
    if crossing_up:
        return 11, "DIF 上穿零轴", False
    if golden_cross:
        return 10, "MACD 金叉", False
    if death_cross or crossing_down:
        return 0, "MACD 死叉", True
    if current["dif"] > current["dea"] and current["dif"] > 0:
        return 11, "MACD 多头", False
    if current["dif"] > current["dea"]:
        return 8, "MACD 修复中", False
    if current["dif"] < 0 and current["dea"] < 0:
        return 0, "MACD 空头", True
    return 4, "MACD 中性", False


def _rsi_wilder(values: Sequence[float], period: int = 12) -> float:
    average_gain = 0.0
    average_loss = 0.0
    for previous, current in zip(values, values[1:]):
        change = current - previous
        average_gain = (average_gain * (period - 1) + max(change, 0.0)) / period
        average_loss = (average_loss * (period - 1) + max(-change, 0.0)) / period
    if average_loss == 0:
        return 100.0 if average_gain > 0 else 50.0
    relative_strength = average_gain / average_loss
    return 100 - 100 / (1 + relative_strength)


def _score_momentum(closes: Sequence[float]) -> tuple[int, str, bool]:
    macd_score, macd_detail, macd_bearish = _macd_state(closes)
    rsi = _rsi_wilder(closes)
    if 50 <= rsi < 65:
        rsi_score, rsi_detail = 7, "RSI 强势但未过热"
    elif 45 <= rsi < 50:
        rsi_score, rsi_detail = 6, "RSI 回到中性偏强"
    elif 40 <= rsi < 45:
        rsi_score, rsi_detail = 4, "RSI 中性偏弱"
    elif 65 <= rsi <= 70:
        rsi_score, rsi_detail = 4, "RSI 偏热"
    elif rsi > 70:
        rsi_score, rsi_detail = 1, "RSI 超买"
    elif rsi >= 30:
        rsi_score, rsi_detail = 3, "RSI 弱势"
    elif macd_bearish:
        rsi_score, rsi_detail = 1, "RSI 超卖，但 MACD 仍偏空"
    else:
        rsi_score, rsi_detail = 3, "RSI 超卖，等待反转确认"
    return min(20, macd_score + rsi_score), f"{macd_detail}；{rsi_detail}（{rsi:.1f}）", macd_bearish


def _score_momentum_from_values(previous_macd: Mapping[str, float], current_macd: Mapping[str, float], rsi: float) -> tuple[int, str, bool]:
    previous_gap = previous_macd["dif"] - previous_macd["dea"]
    current_gap = current_macd["dif"] - current_macd["dea"]
    golden_cross = previous_gap <= 0 < current_gap
    death_cross = previous_gap >= 0 > current_gap
    crossing_up = previous_macd["dif"] <= 0 < current_macd["dif"]
    crossing_down = previous_macd["dif"] >= 0 > current_macd["dif"]
    if golden_cross and current_macd["dif"] > 0:
        macd_score, macd_detail, macd_bearish = 13, "MACD 零轴上金叉", False
    elif crossing_up:
        macd_score, macd_detail, macd_bearish = 11, "DIF 上穿零轴", False
    elif golden_cross:
        macd_score, macd_detail, macd_bearish = 10, "MACD 金叉", False
    elif death_cross or crossing_down:
        macd_score, macd_detail, macd_bearish = 0, "MACD 死叉", True
    elif current_macd["dif"] > current_macd["dea"] and current_macd["dif"] > 0:
        macd_score, macd_detail, macd_bearish = 11, "MACD 多头", False
    elif current_macd["dif"] > current_macd["dea"]:
        macd_score, macd_detail, macd_bearish = 8, "MACD 修复中", False
    elif current_macd["dif"] < 0 and current_macd["dea"] < 0:
        macd_score, macd_detail, macd_bearish = 0, "MACD 空头", True
    else:
        macd_score, macd_detail, macd_bearish = 4, "MACD 中性", False
    if 50 <= rsi < 65:
        rsi_score, rsi_detail = 7, "RSI 强势但未过热"
    elif 45 <= rsi < 50:
        rsi_score, rsi_detail = 6, "RSI 回到中性偏强"
    elif 40 <= rsi < 45:
        rsi_score, rsi_detail = 4, "RSI 中性偏弱"
    elif 65 <= rsi <= 70:
        rsi_score, rsi_detail = 4, "RSI 偏热"
    elif rsi > 70:
        rsi_score, rsi_detail = 1, "RSI 超买"
    elif rsi >= 30:
        rsi_score, rsi_detail = 3, "RSI 弱势"
    elif macd_bearish:
        rsi_score, rsi_detail = 1, "RSI 超卖，但 MACD 仍偏空"
    else:
        rsi_score, rsi_detail = 3, "RSI 超卖，等待反转确认"
    return min(20, macd_score + rsi_score), f"{macd_detail}；{rsi_detail}（{rsi:.1f}）", macd_bearish


def _score_volume(closes: Sequence[float], volumes: Sequence[Optional[float]]) -> tuple[int, str]:
    baseline = volumes[-21:-1]
    latest_volume = volumes[-1]
    if latest_volume is None or len(baseline) < 20 or any(value is None for value in baseline):
        return 4, "成交量数据不足，量价中性"
    average_volume = sum(float(value) for value in baseline) / len(baseline)
    if average_volume <= 0:
        return 4, "成交量数据不足，量价中性"
    ratio = latest_volume / average_volume
    price_up = closes[-1] > closes[-2]
    if ratio >= 1.25:
        return (10, f"放量上涨（相对 20 日量比 {ratio:.2f}）") if price_up else (1, f"放量下跌（相对 20 日量比 {ratio:.2f}）")
    if ratio <= 0.75:
        return (4, f"缩量上涨（相对 20 日量比 {ratio:.2f}）") if price_up else (8, f"缩量回调（相对 20 日量比 {ratio:.2f}）")
    return (6, f"量能正常（相对 20 日量比 {ratio:.2f}）") if price_up else (5, f"量能正常但价格走弱（相对 20 日量比 {ratio:.2f}）")


def _score_risk(close: float, ma20: float, ma60: float, atr_percentage: float) -> tuple[int, str]:
    if close >= ma20 >= ma60:
        score, environment = 15, "站上 MA20/MA60"
    elif close >= ma60:
        score, environment = 11, "站上 MA60，短线仍待修复"
    elif close >= ma20:
        score, environment = 8, "仅站上 MA20，中期环境偏弱"
    else:
        score, environment = 2, "跌破 MA20/MA60"
    if atr_percentage > 4:
        penalty, volatility = 5, "波动偏高"
    elif atr_percentage > 2.5:
        penalty, volatility = 3, "波动较大"
    elif atr_percentage > 1.5:
        penalty, volatility = 1, "波动正常"
    else:
        penalty, volatility = 0, "波动平稳"
    return max(0, score - penalty), f"{environment}；ATR {atr_percentage:.1f}%（{volatility}）"


def _apply_hard_cap(factors: list[dict[str, Any]], maximum: int, reason: str) -> int:
    total_score = sum(item["score"] for item in factors)
    excess = max(0, total_score - maximum)
    for key in ("entry", "momentum", "volume", "risk", "trend"):
        if not excess:
            break
        factor = next(item for item in factors if item["key"] == key)
        deduction = min(excess, factor["score"])
        if deduction:
            factor["score"] -= deduction
            factor["detail"] = f"{factor['detail']}；{reason}"
            excess -= deduction
    return sum(item["score"] for item in factors)


def _rescale_factor(factor: dict[str, Any], max_score: int, *, score: int | None = None, detail_suffix: str = "") -> dict[str, Any]:
    ratio = factor["score"] / factor["max_score"] if factor["max_score"] else 0
    scaled_score = int(round(max_score * ratio)) if score is None else score
    return _factor(factor["key"], factor["name"], max(0, min(max_score, scaled_score)), max_score, f"{factor['detail']}{detail_suffix}")


def _v3_entry_score(close: float, ma5: float) -> tuple[int, str]:
    bias = (close - ma5) / ma5 * 100 if ma5 else 0.0
    if -5 <= bias < 0:
        return 9, f"回踩 MA5 下方（{bias:.1f}%），保留低吸价值"
    if 0 <= bias < 5:
        return 8, f"MA5 上方强势区（{bias:.1f}%），不过度惩罚偏离"
    if 5 <= bias < 8:
        return 5, f"偏离 MA5 较高（{bias:.1f}%），谨慎追高"
    if bias < -8:
        return 3, f"跌离 MA5 过远（{bias:.1f}%），等待修复"
    return 2, f"偏离 MA5 过高（{bias:.1f}%），降低追涨权重"


def _v3_factors(base_factors: list[dict[str, Any]], close: float, ma5: float) -> list[dict[str, Any]]:
    by_key = {factor["key"]: factor for factor in base_factors}
    entry_score, entry_detail = _v3_entry_score(close, ma5)
    return [
        _rescale_factor(by_key["trend"], 40, detail_suffix="；V3 提高趋势权重"),
        _factor("entry", "入场位置", entry_score, 10, entry_detail),
        _rescale_factor(by_key["momentum"], 15, detail_suffix="；V3 降低动量事件权重"),
        _rescale_factor(by_key["volume"], 10),
        _rescale_factor(by_key["risk"], 25, detail_suffix="；V3 风险项更多影响仓位"),
    ]


def calculate_index_score(bars: Sequence[Any], algorithm_version: str = DEFAULT_ALGORITHM_VERSION) -> dict[str, Any]:
    if algorithm_version not in SUPPORTED_ALGORITHM_VERSIONS:
        raise ValueError(f"unsupported score algorithm version: {algorithm_version}")
    if len(bars) < MINIMUM_BAR_COUNT:
        return {
            "available": False,
            "total_score": None,
            "action": None,
            "conclusion": None,
            "factors": [],
            "message": f"至少需要 {MINIMUM_BAR_COUNT} 个交易日的数据才能评分",
        }

    closes = [_number(bar, "close") for bar in bars]
    if any(value is None for value in closes):
        return {
            "available": False,
            "total_score": None,
            "action": None,
            "conclusion": None,
            "factors": [],
            "message": "收盘价数据不完整，暂无法评分",
        }
    close_values = [float(value) for value in closes]
    highs = [float(_number(bar, "high", close) or close) for bar, close in zip(bars, close_values)]
    lows = [float(_number(bar, "low", close) or close) for bar, close in zip(bars, close_values)]
    volumes = [_number(bar, "volume") for bar in bars]
    ma5_values = _moving_average(close_values, 5)
    ma10_values = _moving_average(close_values, 10)
    ma20_values = _moving_average(close_values, 20)
    ma60_values = _moving_average(close_values, 60)
    ma5, ma10, ma20, ma60 = ma5_values[-1], ma10_values[-1], ma20_values[-1], ma60_values[-1]
    assert ma5 is not None and ma10 is not None and ma20 is not None and ma60 is not None
    atr_percentage = _atr_percentage(close_values, highs, lows)
    trend_score, trend_detail = _score_trend(ma5, ma10, ma20, ma60, ma20_values[-5], ma60_values[-5])
    entry_score, entry_detail = _score_entry(close_values[-1], ma5, ma10, atr_percentage)
    momentum_score, momentum_detail, macd_bearish = _score_momentum(close_values)
    volume_score, volume_detail = _score_volume(close_values, volumes)
    risk_score, risk_detail = _score_risk(close_values[-1], ma20, ma60, atr_percentage)
    factors = [
        _factor("trend", "趋势", trend_score, 35, trend_detail),
        _factor("entry", "入场位置", entry_score, 20, entry_detail),
        _factor("momentum", "动量", momentum_score, 20, momentum_detail),
        _factor("volume", "量价", volume_score, 10, volume_detail),
        _factor("risk", "风险过滤", risk_score, 15, risk_detail),
    ]
    if algorithm_version == "v3":
        factors = _v3_factors(factors, close_values[-1], ma5)
    if ma5 <= ma10 <= ma20:
        total_score = _apply_hard_cap(factors, 59, "空头排列，合计最高 59 分")
    else:
        total_score = sum(item["score"] for item in factors)
    if close_values[-1] < ma20 and close_values[-1] < ma60 and macd_bearish:
        total_score = _apply_hard_cap(factors, 39, "跌破 MA20/MA60 且 MACD 偏空，合计最高 39 分")
    action, conclusion = decision_for_score(total_score)
    return {
        "algorithm_version": algorithm_version,
        "available": True,
        "total_score": total_score,
        "action": action,
        "conclusion": conclusion,
        "factors": factors,
        "message": None,
    }


def _rsi_wilder_series(values: Sequence[float], period: int = 12) -> list[float]:
    result = [50.0] * len(values)
    average_gain = 0.0
    average_loss = 0.0
    for index, (previous, current) in enumerate(zip(values, values[1:]), start=1):
        change = current - previous
        average_gain = (average_gain * (period - 1) + max(change, 0.0)) / period
        average_loss = (average_loss * (period - 1) + max(-change, 0.0)) / period
        if average_loss == 0:
            result[index] = 100.0 if average_gain > 0 else 50.0
        else:
            relative_strength = average_gain / average_loss
            result[index] = 100 - 100 / (1 + relative_strength)
    return result


def calculate_score_history(bars: Sequence[Any], algorithm_version: str = DEFAULT_ALGORITHM_VERSION) -> list[dict[str, Any]]:
    if algorithm_version not in SUPPORTED_ALGORITHM_VERSIONS:
        raise ValueError(f"unsupported score algorithm version: {algorithm_version}")
    history: list[dict[str, Any]] = []
    if len(bars) < MINIMUM_BAR_COUNT:
        return history
    closes = [_number(bar, "close") for bar in bars]
    if any(value is None for value in closes):
        return history
    close_values = [float(value) for value in closes]
    highs = [float(_number(bar, "high", close) or close) for bar, close in zip(bars, close_values)]
    lows = [float(_number(bar, "low", close) or close) for bar, close in zip(bars, close_values)]
    volumes = [_number(bar, "volume") for bar in bars]
    ma5_values = _moving_average(close_values, 5)
    ma10_values = _moving_average(close_values, 10)
    ma20_values = _moving_average(close_values, 20)
    ma60_values = _moving_average(close_values, 60)
    macd_values = macd(close_values)
    rsi_values = _rsi_wilder_series(close_values)
    true_ranges = []
    for index, close in enumerate(close_values):
        if index == 0:
            true_ranges.append(highs[index] - lows[index])
        else:
            previous_close = close_values[index - 1]
            true_ranges.append(max(highs[index] - lows[index], abs(highs[index] - previous_close), abs(lows[index] - previous_close)))
    for index in range(MINIMUM_BAR_COUNT - 1, len(bars)):
        ma5, ma10, ma20, ma60 = ma5_values[index], ma10_values[index], ma20_values[index], ma60_values[index]
        previous_ma20, previous_ma60 = ma20_values[index - 4], ma60_values[index - 4]
        if ma5 is None or ma10 is None or ma20 is None or ma60 is None:
            continue
        atr_window = true_ranges[max(0, index - 13):index + 1]
        atr_percentage = sum(atr_window) / len(atr_window) / close_values[index] * 100 if close_values[index] else 0.0
        trend_score, trend_detail = _score_trend(ma5, ma10, ma20, ma60, previous_ma20, previous_ma60)
        entry_score, entry_detail = _score_entry(close_values[index], ma5, ma10, atr_percentage)
        momentum_score, momentum_detail, macd_bearish = _score_momentum_from_values(macd_values[index - 1], macd_values[index], rsi_values[index])
        volume_score, volume_detail = _score_volume(close_values[:index + 1], volumes[:index + 1])
        risk_score, risk_detail = _score_risk(close_values[index], ma20, ma60, atr_percentage)
        factors = [
            _factor("trend", "趋势", trend_score, 35, trend_detail),
            _factor("entry", "入场位置", entry_score, 20, entry_detail),
            _factor("momentum", "动量", momentum_score, 20, momentum_detail),
            _factor("volume", "量价", volume_score, 10, volume_detail),
            _factor("risk", "风险过滤", risk_score, 15, risk_detail),
        ]
        if algorithm_version == "v3":
            factors = _v3_factors(factors, close_values[index], ma5)
        if ma5 <= ma10 <= ma20:
            total_score = _apply_hard_cap(factors, 59, "空头排列，合计最高 59 分")
        else:
            total_score = sum(item["score"] for item in factors)
        if close_values[index] < ma20 and close_values[index] < ma60 and macd_bearish:
            total_score = _apply_hard_cap(factors, 39, "跌破 MA20/MA60 且 MACD 偏空，合计最高 39 分")
        action, conclusion = decision_for_score(total_score)
        history.append({
            "date": _field(bars[index], "trade_date", _field(bars[index], "date")),
            "algorithm_version": algorithm_version,
            "available": True,
            "total_score": total_score,
            "action": action,
            "conclusion": conclusion,
            "factors": factors,
            "message": None,
        })
    return history
