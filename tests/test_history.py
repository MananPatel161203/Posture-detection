"""Real temporary SQLite databases, deterministic session clocks."""
import csv
import sqlite3
import tempfile
import unittest
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

from posture_ai.engine import State
from posture_ai.session import SessionTracker, time_label, percent_label
from posture_ai.storage import HistoryStore, database_path, EXPORTS

WALL = datetime(2026, 12, 30, 23, 58, tzinfo=timezone(timedelta(hours=-6)))


class HistoryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.store = HistoryStore(self.root / "history.sqlite3")

    def tearDown(self):
        self.temp.cleanup()

    def tracker(self, **kwargs):
        return SessionTracker(self.store, 0, wall_time=WALL, **kwargs)

    def test_empty_database(self):
        self.assertEqual(self.store.recent_sessions(), [])
        self.assertEqual(self.store.daily(), [])

    def test_private_path_override(self):
        with patch.dict("os.environ", {"POSTUREAI_HOME": str(self.root)}):
            self.assertEqual(database_path(), self.root / "posture_history_v1.sqlite3")

    def test_schema_version(self):
        with self.store.connection() as conn:
            self.assertEqual(conn.execute("PRAGMA user_version").fetchone()[0], 1)
        path = self.root / "future.db"
        # sqlite3's context manager commits/rolls back but does not close.
        # Close the fixture explicitly so Windows can remove the file.
        with closing(sqlite3.connect(path)) as conn, conn:
            conn.execute("PRAGMA user_version=99")
        with self.assertRaisesRegex(ValueError, "Unsupported"):
            HistoryStore(path)
        path.unlink()

    def test_foreign_keys(self):
        with self.assertRaises(sqlite3.IntegrityError):
            with self.store.connection() as conn:
                conn.execute("INSERT INTO posture_intervals VALUES(?,?,?,?,?)",
                             ("nonexistent", 0, 500, "upright", "rule"))

    def test_bad_checkpoint_rolls_back(self):
        track = self.tracker()
        with self.assertRaises(sqlite3.IntegrityError):
            self.store.checkpoint(track.session_id, [
                (0, 500, "upright", "rule"), (500, 1000, "wrong", "rule")
            ], [], 1000)
        row = self.store.recent_sessions()[0]
        self.assertEqual(row["elapsed_ms"], 0)
        self.assertEqual(row["upright_ms"], 0)

    def test_checkpoint_rejects_gap_or_wrong_elapsed(self):
        track = self.tracker()
        with self.assertRaisesRegex(ValueError, "contiguous"):
            self.store.checkpoint(track.session_id, [(1, 500, "upright", "rule")], [], 500)
        with self.assertRaisesRegex(ValueError, "elapsed"):
            self.store.checkpoint(track.session_id, [(0, 500, "upright", "rule")], [], 600)

    def test_completed_session_rejects_append(self):
        track = self.tracker()
        track.finish(.5, "closed")
        with self.assertRaisesRegex(ValueError, "already complete"):
            self.store.checkpoint(track.session_id, [], [], 500)

    def test_partitioned_durations_and_score(self):
        t = self.tracker()
        t.observe(.5, State.GOOD, "Rule-based")
        t.observe(1, State.GOOD, "Rule-based")
        t.observe(1.5, State.SLOUCH, "Rule-based", alert=True)
        t.observe(2, State.SLOUCH, "Rule-based")
        t.observe(2.5, State.UNKNOWN, "Rule-based")
        t.observe(3, excluded="training")
        t.observe(3.5, excluded="training")
        t.observe(4, State.GOOD, "Rule-based")
        t.finish(4.5, "stopped")
        row = self.store.recent_sessions()[0]
        self.assertEqual([row[k] for k in ("elapsed_ms", "upright_ms", "slouch_ms", "unknown_ms", "excluded_ms")],
                         [4500, 1500, 1000, 1000, 1000])
        self.assertAlmostEqual(row["score_pct"], 60)
        self.assertAlmostEqual(row["coverage_pct"], 100 * 2500 / 3500)
        self.assertEqual(row["alert_count"], 1)
        self.assertEqual(row["slouch_episodes"], 1)
        for key, value in t.snapshot().items():
            self.assertAlmostEqual(row[key], value)

    def test_unknown_no_score(self):
        t = self.tracker()
        t.observe(.5, State.CHECKING, "Rule-based")
        t.finish(1, "stopped")
        row = self.store.recent_sessions()[0]
        self.assertEqual(row["unknown_ms"], 1000)
        self.assertIsNone(row["score_pct"])
        self.assertEqual(row["coverage_pct"], 0)

    def test_excluded_entire_session(self):
        t = self.tracker()
        t.observe(0, excluded="calibration")
        t.finish(.5, "stopped")
        row = self.store.recent_sessions()[0]
        self.assertEqual(row["excluded_ms"], 500)
        self.assertIsNone(row["score_pct"])
        self.assertIsNone(row["coverage_pct"])

    def test_stale_frame_gap_is_unknown(self):
        t = self.tracker()
        t.observe(0, State.GOOD, "Rule-based")
        t.observe(2, State.SLOUCH, "Rule-based")
        t.finish(2.5, "stopped")
        row = self.store.recent_sessions()[0]
        self.assertEqual(row["unknown_ms"], 2000)
        self.assertEqual(row["upright_ms"], 0)
        self.assertEqual(row["slouch_ms"], 500)

    def test_slow_stop_does_not_extrapolate(self):
        t = self.tracker()
        t.observe(0, State.GOOD, "Rule-based")
        t.finish(3, "closed")
        self.assertEqual(self.store.recent_sessions()[0]["unknown_ms"], 3000)

    def test_checkpoint_persists_across_reopen(self):
        t = self.tracker(flush_ms=500)
        t.observe(0, State.GOOD, "Rule-based")
        t.observe(.5, State.GOOD, "Rule-based")
        reopened = HistoryStore(self.store.path)
        row = reopened.recent_sessions()[0]
        self.assertEqual(row["status"], "open")
        self.assertEqual(row["upright_ms"], 500)
        self.assertEqual(reopened.daily(), [])
        t.finish(1, "stopped")
        self.assertEqual(reopened.recent_sessions()[0]["upright_ms"], 1000)
        self.assertEqual(reopened.daily()[0]["session_count"], 1)

    def test_flush_idempotence_and_coalescing(self):
        t = self.tracker(flush_ms=10000)
        t.observe(0, State.GOOD, "Rule-based")
        t.observe(.2, State.GOOD, "Rule-based")
        t.observe(.4, State.GOOD, "Rule-based")
        t.flush()
        t.flush()
        t.finish(.6, "stopped")
        with self.store.connection() as conn:
            rows = conn.execute("SELECT start_ms,end_ms FROM posture_intervals ORDER BY start_ms").fetchall()
        self.assertEqual([tuple(row) for row in rows], [(0, 400), (400, 600)])
        self.assertEqual(self.store.recent_sessions()[0]["upright_ms"], 600)

    def test_slouch_episodes_and_detector_sources(self):
        t = self.tracker(flush_ms=500)
        t.observe(0, State.SLOUCH, "Rule-based", alert=True)
        t.observe(.5, State.SLOUCH, "ML model")
        t.observe(1, State.SLOUCH, "Rule fallback")
        t.observe(1.5, State.UNKNOWN, "Rule-based")
        t.observe(2, State.SLOUCH, "Rule-based")
        t.finish(2.5, "stopped")
        row = self.store.recent_sessions()[0]
        self.assertEqual(row["slouch_episodes"], 2)
        self.assertEqual(row["slouch_ms"], 2000)
        self.assertEqual(row["ml_ms"], 500)
        self.assertEqual(row["fallback_ms"], 500)
        self.assertEqual(row["alert_count"], 1)

    def test_training_alert_not_counted(self):
        t = self.tracker()
        t.observe(0, State.SLOUCH, "ML model", excluded="training", alert=True)
        t.finish(.5, "stopped")
        row = self.store.recent_sessions()[0]
        self.assertEqual(row["alert_count"], 0)
        self.assertEqual(row["excluded_ms"], 500)

    def test_daily_weighted_aggregation(self):
        a = self.tracker()
        a.observe(0, State.GOOD, "Rule-based")
        a.finish(.5, "stopped")
        b = self.tracker()
        b.observe(0, State.SLOUCH, "Rule-based")
        b.observe(.5, State.SLOUCH, "Rule-based")
        b.observe(1, State.SLOUCH, "Rule-based")
        b.finish(1.5, "stopped")
        row = self.store.daily()[0]
        self.assertEqual(row["session_count"], 2)
        self.assertEqual(row["elapsed_ms"], 2000)
        self.assertEqual(row["score_pct"], 25)
        self.assertEqual(row["coverage_pct"], 100)

    def test_local_date_and_utc_timestamp(self):
        t = self.tracker()
        t.finish(.5, "closed")
        row = self.store.recent_sessions()[0]
        self.assertEqual(row["start_local_date"], "2026-12-30")
        self.assertTrue(row["started_at_utc"].startswith("2026-12-31T05:58:00"))
        self.assertEqual(row["stop_reason"], "closed")

    def test_export_produces_consistent_csvs(self):
        t = self.tracker()
        t.observe(0, State.SLOUCH, "Rule-based", alert=True)
        t.finish(.5, "closed")
        directory = self.store.export(self.root / "exports")
        self.assertEqual({p.name for p in directory.iterdir()}, {name for name, _ in EXPORTS})
        with (directory / "sessions.csv").open(encoding="utf-8-sig", newline="") as handle:
            row = next(csv.DictReader(handle))
            self.assertEqual(row["slouch_ms"], "500")
            self.assertEqual(row["alert_count"], "1")
        with (directory / "daily_summary.csv").open(encoding="utf-8-sig", newline="") as handle:
            self.assertEqual(next(csv.DictReader(handle))["session_count"], "1")
        with (directory / "posture_intervals.csv").open(encoding="utf-8-sig", newline="") as handle:
            self.assertEqual(next(csv.DictReader(handle))["posture"], "slouch")
        with (directory / "alert_events.csv").open(encoding="utf-8-sig", newline="") as handle:
            self.assertEqual(next(csv.DictReader(handle))["source"], "rule")
        self.assertNotEqual(directory, self.store.export(self.root / "exports"))

    def test_empty_export_has_headers(self):
        directory = self.store.export(self.root / "exports")
        for name, _ in EXPORTS:
            with (directory / name).open(encoding="utf-8-sig") as handle:
                self.assertTrue(handle.readline().strip())
                self.assertEqual(handle.readline(), "")

    def test_clock_and_finish_idempotence(self):
        t = self.tracker()
        t.observe(.5, State.GOOD, "Rule-based")
        with self.assertRaisesRegex(ValueError, "backward"):
            t.observe(.4, State.GOOD, "Rule-based")
        t.finish(1, "stopped")
        t.finish(2, "stopped")
        self.assertEqual(self.store.recent_sessions()[0]["elapsed_ms"], 1000)

    def test_display_formatting(self):
        self.assertEqual(time_label(3661000), "01:01:01")
        self.assertEqual(percent_label(None), "—")
        self.assertEqual(percent_label(83.2), "83%")


if __name__ == "__main__":
    unittest.main()
