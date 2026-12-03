import datetime as dt
import importlib.util
from pathlib import Path
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("calendar_guard", Path(__file__).with_name("guard_match_calendar.py"))
guard = importlib.util.module_from_spec(spec)
spec.loader.exec_module(guard)


class ScheduleTests(unittest.TestCase):
    def now(self, hour=5, minute=56, date="2026-12-10"):
        return dt.datetime.fromisoformat(f"{date}T{hour:02}:{minute:02}:00").replace(tzinfo=guard.TZ)

    def allowed(self, schedule, now, started=False):
        with patch.object(guard, "check_started_today", return_value=started):
            return guard.decision("schedule", schedule, now)[0]

    def test_primary_before_deadline_and_backup_when_missing(self):
        self.assertTrue(self.allowed(guard.PRIMARY, self.now()))
        self.assertTrue(self.allowed(guard.PRIMARY, self.now(8, 46)))
        self.assertTrue(self.allowed(guard.BACKUP, self.now(8, 47)))

    def test_delayed_primary_expires_even_without_backup(self):
        self.assertFalse(self.allowed(guard.PRIMARY, self.now(8, 47)))
        self.assertFalse(self.allowed(guard.PRIMARY, self.now(19)))

    def test_already_started_prevents_both_runs(self):
        for schedule in (guard.PRIMARY, guard.BACKUP):
            self.assertFalse(self.allowed(schedule, self.now(), started=True))

    def test_old_schedule_and_next_day_are_skipped(self):
        self.assertFalse(self.allowed("0 9 * * 4", self.now()))
        self.assertFalse(self.allowed(guard.BACKUP, self.now(date="2026-12-11")))

    def test_manual_and_push_do_not_query_history(self):
        with patch.object(guard, "check_started_today", side_effect=AssertionError):
            for event in ("push", "workflow_dispatch"):
                self.assertTrue(guard.decision(event, None, self.now())[0])

    def test_summer_and_winter_deadline_use_brussels_time(self):
        for date in ("2026-07-02", "2026-12-10"):
            self.assertTrue(self.allowed(guard.PRIMARY, self.now(8, 46, date)))
            self.assertFalse(self.allowed(guard.PRIMARY, self.now(8, 47, date)))

    def history(self, step):
        def pages(path, key):
            if key == "workflow_runs":
                return iter([{"id": 123}])
            self.assertIn("filter=all", path)
            return iter([{"steps": [step]}])
        return pages

    def test_started_check_including_failure_or_previous_attempt_blocks(self):
        for conclusion in ("success", "failure", "cancelled", None):
            step = dict(name=guard.CHECK_STEP, status="completed" if conclusion else "in_progress",
                        conclusion=conclusion, started_at="2026-12-10T04:56:00Z")
            with patch.object(guard, "api_pages", side_effect=self.history(step)):
                self.assertTrue(guard.check_started_today(self.now(8, 47)))

    def test_skipped_or_pending_check_does_not_block_backup(self):
        for status, conclusion, started in (("completed", "skipped", "2026-12-10T07:47:00Z"),
                                             ("queued", None, None)):
            step = dict(name=guard.CHECK_STEP, status=status, conclusion=conclusion, started_at=started)
            with patch.object(guard, "api_pages", side_effect=self.history(step)):
                self.assertFalse(guard.check_started_today(self.now(8, 47)))

    def test_other_step_or_other_day_does_not_block(self):
        for name, started in (("Test vergelijking", "2026-12-10T04:56:00Z"),
                              (guard.CHECK_STEP, "2026-12-09T04:56:00Z")):
            step = dict(name=name, status="completed", conclusion="success", started_at=started)
            with patch.object(guard, "api_pages", side_effect=self.history(step)):
                self.assertFalse(guard.check_started_today(self.now(8, 47)))

    def test_history_error_fails_closed(self):
        with patch.object(guard, "check_started_today", side_effect=RuntimeError("API unavailable")):
            with self.assertRaises(RuntimeError):
                guard.decision("schedule", guard.BACKUP, self.now(8, 47))


if __name__ == "__main__":
    unittest.main()
