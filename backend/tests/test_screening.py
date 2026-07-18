import unittest

from app.screening import is_above_water_cross, recent_above_water_cross, thirty_day_growth


class ScreeningTests(unittest.TestCase):
    def test_water_cross_requires_both_lines_above_zero(self):
        self.assertTrue(is_above_water_cross({"dif": 0.1, "dea": 0.2}, {"dif": 0.3, "dea": 0.2}))
        self.assertFalse(is_above_water_cross({"dif": -0.2, "dea": -0.1}, {"dif": 0.1, "dea": -0.1}))


    def test_recent_water_cross_only_uses_last_two_days(self):
        self.assertTrue(recent_above_water_cross([
            {"dif": 0.2, "dea": 0.1},
            {"dif": 0.1, "dea": 0.2},
            {"dif": 0.4, "dea": 0.2},
        ]))


    def test_thirty_day_growth_requires_more_than_twenty_rising_days_and_twenty_percent(self):
        closes = [100 + index * 0.8 for index in range(30)]
        result = thirty_day_growth(closes)
        self.assertTrue(result["eligible"])
        self.assertEqual(result["rising_days"], 29)
        self.assertAlmostEqual(result["growth_rate"], 0.232)


    def test_thirty_day_growth_rejects_insufficient_data(self):
        result = thirty_day_growth([100] * 29)
        self.assertEqual(result, {"eligible": False, "rising_days": 0, "growth_rate": None})
