from __future__ import annotations

from typing import Any, Dict, Iterable, List, Sequence


def is_above_water_cross(previous: Dict[str, float], current: Dict[str, float]) -> bool:
    """A water golden cross means DIF crosses DEA while both are above zero."""
    return (
        previous["dif"] <= previous["dea"]
        and current["dif"] > current["dea"]
        and current["dif"] > 0
        and current["dea"] > 0
    )


def recent_above_water_cross(indicators: Sequence[Dict[str, float]]) -> bool:
    if len(indicators) < 2:
        return False
    return is_above_water_cross(indicators[-2], indicators[-1])


def thirty_day_growth(closes: Iterable[float]) -> Dict[str, Any]:
    values = [float(value) for value in closes]
    if len(values) < 30:
        return {"eligible": False, "rising_days": 0, "growth_rate": None}
    window = values[-30:]
    rising_days = sum(1 for previous, current in zip(window, window[1:]) if current > previous)
    growth_rate = window[-1] / window[0] - 1 if window[0] else 0
    return {
        "eligible": rising_days > 20 and growth_rate >= 0.20,
        "rising_days": rising_days,
        "growth_rate": growth_rate,
    }

