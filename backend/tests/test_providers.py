import unittest
from datetime import date

import pandas as pd

from app.providers import AkShareProvider, IndexInfo


class FakeAkShare:
    def __init__(self):
        self.calls = []

    def stock_zh_index_daily(self, symbol):
        self.calls.append(("cn", symbol))
        return pd.DataFrame([
            {"date": date(2026, 7, 15), "open": 100, "high": 103, "low": 99, "close": 102, "volume": 1000},
            {"date": date(2026, 7, 16), "open": 102, "high": 105, "low": 101, "close": 104, "volume": 1200},
        ])

    def stock_hk_index_daily_sina(self, symbol):
        self.calls.append(("hk", symbol))
        return self.stock_zh_index_daily(symbol)


class ProviderTests(unittest.TestCase):
    def test_cn_index_uses_sina_symbol_and_filters_dates(self):
        client = FakeAkShare()
        provider = AkShareProvider(client=client)

        bars = provider.list_bars(IndexInfo("000300", "沪深300"), start=date(2026, 7, 16))

        self.assertEqual(client.calls, [("cn", "sh000300")])
        self.assertEqual(len(bars), 1)
        self.assertEqual(bars[0].close, 104)

    def test_hk_index_uses_sina_hk_endpoint(self):
        client = FakeAkShare()
        provider = AkShareProvider(client=client)

        provider.list_bars(IndexInfo("HSI", "恒生指数", "HK"))

        self.assertEqual(client.calls[0], ("hk", "HSI"))

