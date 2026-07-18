import unittest

from app.indicators import ema, macd


class IndicatorTests(unittest.TestCase):
    def test_ema_uses_first_value_as_seed(self):
        self.assertEqual(ema([10, 12, 14], 2), [10.0, 11.333333333333334, 13.11111111111111])


    def test_macd_returns_aligned_dif_dea_histogram(self):
        result = macd([float(value) for value in range(1, 40)])
        self.assertEqual(len(result), 39)
        self.assertEqual(set(result[-1]), {"dif", "dea", "histogram"})
        self.assertGreater(result[-1]["dif"], 0)
