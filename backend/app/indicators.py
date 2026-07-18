from __future__ import annotations

from typing import Iterable, List, Dict, Any


def ema(values: Iterable[float], period: int) -> List[float]:
    """Return an EMA series using the first value as the seed."""
    values = [float(value) for value in values]
    if not values:
        return []
    alpha = 2 / (period + 1)
    result = [values[0]]
    for value in values[1:]:
        result.append((value - result[-1]) * alpha + result[-1])
    return result


def macd(values: Iterable[float], fast: int = 12, slow: int = 26, signal: int = 9) -> List[Dict[str, Any]]:
    """Calculate DIF, DEA and histogram for a close-price sequence."""
    closes = [float(value) for value in values]
    if not closes:
        return []
    fast_ema = ema(closes, fast)
    slow_ema = ema(closes, slow)
    dif = [fast_value - slow_value for fast_value, slow_value in zip(fast_ema, slow_ema)]
    dea = ema(dif, signal)
    return [
        {"dif": round(dif_value, 8), "dea": round(dea_value, 8), "histogram": round((dif_value - dea_value) * 2, 8)}
        for dif_value, dea_value in zip(dif, dea)
    ]

