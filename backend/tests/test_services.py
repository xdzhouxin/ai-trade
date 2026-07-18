import unittest
from datetime import date

from app.services import choose_sync_start


class SyncStartTests(unittest.TestCase):
    def test_existing_short_history_triggers_full_backfill(self):
        self.assertEqual(
            choose_sync_start(date(2021, 7, 19), date(2026, 7, 16), date(2011, 1, 1)),
            date(2011, 1, 1),
        )

    def test_complete_history_only_refreshes_recent_overlap(self):
        self.assertEqual(
            choose_sync_start(date(2011, 1, 3), date(2026, 7, 16), date(2011, 1, 1)),
            date(2026, 7, 9),
        )

