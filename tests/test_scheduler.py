from __future__ import annotations

import unittest
from datetime import datetime
from zoneinfo import ZoneInfo

from scheduler import should_run_startup_catchup

WIB = ZoneInfo("Asia/Jakarta")


class TestSchedulerCatchup(unittest.TestCase):
    def test_workday_after_schedule_triggers_catchup(self) -> None:
        now = datetime(2026, 12, 9, 15, 5, tzinfo=WIB)  # Rabu 15:05
        self.assertTrue(should_run_startup_catchup(now, 15, 0))

    def test_workday_before_schedule_does_not_trigger(self) -> None:
        now = datetime(2026, 12, 9, 14, 59, tzinfo=WIB)  # Rabu 14:59
        self.assertFalse(should_run_startup_catchup(now, 15, 0))

    def test_weekend_does_not_trigger_catchup(self) -> None:
        now = datetime(2026, 12, 12, 16, 0, tzinfo=WIB)  # Sabtu 16:00
        self.assertFalse(should_run_startup_catchup(now, 15, 0))


if __name__ == "__main__":
    unittest.main()
