from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from typing import Iterable, Optional, Protocol


@dataclass
class IndexInfo:
    code: str
    name: str
    market: str = "CN"


@dataclass
class Bar:
    trade_date: date
    open: float
    high: float
    low: float
    close: float
    volume: Optional[float] = None
    amount: Optional[float] = None


class DataProvider(Protocol):
    def list_bars(self, index: IndexInfo, start: Optional[date] = None, end: Optional[date] = None) -> Iterable[Bar]: ...


class AkShareProvider:
    """AkShare adapter using Sina endpoints, which cover the MVP index universe."""

    def __init__(self, client=None):
        self.client = client

    def _client(self):
        if self.client is None:
            import akshare as ak

            self.client = ak
        return self.client

    @staticmethod
    def _cn_symbol(code: str) -> str:
        return f"sz{code}" if code.startswith("399") else f"sh{code}"

    def list_bars(self, index: IndexInfo, start: Optional[date] = None, end: Optional[date] = None) -> list[Bar]:
        client = self._client()
        if index.market == "HK":
            frame = client.stock_hk_index_daily_sina(symbol=index.code)
        else:
            frame = client.stock_zh_index_daily(symbol=self._cn_symbol(index.code))
        bars: list[Bar] = []
        for row in frame.to_dict("records"):
            raw_date = row["date"]
            if isinstance(raw_date, datetime):
                raw_date = raw_date.date()
            elif not isinstance(raw_date, date):
                raw_date = date.fromisoformat(str(raw_date)[:10])
            if start and raw_date < start:
                continue
            if end and raw_date > end:
                continue
            bars.append(Bar(
                trade_date=raw_date,
                open=float(row["open"]),
                high=float(row["high"]),
                low=float(row["low"]),
                close=float(row["close"]),
                volume=float(row["volume"]) if row.get("volume") is not None else None,
            ))
        return bars


DEFAULT_INDICES = [
    IndexInfo("000300", "沪深300"),
    IndexInfo("000905", "中证500"),
    IndexInfo("000852", "中证1000"),
    IndexInfo("000001", "上证指数"),
    IndexInfo("399001", "深证成指"),
    IndexInfo("399006", "创业板指"),
    IndexInfo("000688", "科创50"),
    IndexInfo("HSI", "恒生指数", "HK"),
]
