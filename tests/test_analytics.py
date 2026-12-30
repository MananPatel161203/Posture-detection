"""Real temporary SQLite history, deterministic periods, headless chart validation."""
import json
import math
import tempfile
import unittest
from datetime import date, datetime, timezone
from pathlib import Path
from unittest.mock import patch

from matplotlib.backends.backend_agg import FigureCanvasAgg

from posture_ai.analytics import (
    Bucket, DateRange, Totals, bucket_bounds, change_points, compact_duration,
    load_dashboard, rollup,
)
from posture_ai.charts import build_figure
from posture_ai.engine import State
from posture_ai.session import SessionTracker
from posture_ai.storage import HistoryStore
from posture_ai.theme import load_theme, save_theme, preference_path


class PeriodTests(unittest.TestCase):
    def test_recent_inclusive(self):
        period = DateRange.recent(7, date(2026, 12, 30))
        self.assertEqual((period.start, period.end, period.days),
                         (date(2026, 12, 24), date(2026, 12, 30), 7))
        previous = period.previous()
        self.assertEqual((previous.start, previous.end),
                         (date(2026, 12, 17), date(2026, 12, 23)))

    def test_parse_rejects_invalid_dates_and_reversed_range(self):
        for a, b in (("2026-02-30", "2026-03-01"), ("2026-2-01", "2026-03-01"),
                     ("2026-03-02", "2026-03-01"), ("2026-03-01", "")):
            with self.assertRaises(ValueError):
                DateRange.parse(a, b)

    def test_range_limit(self):
        with self.assertRaises(ValueError):
            DateRange.parse("2000-01-01", "2026-01-01")

    def test_week_monday_bounds(self):
        self.assertEqual(bucket_bounds(date(2026, 12, 30), "week"),
                         (date(2026, 12, 28), date(2027, 1, 3)))

    def test_month_leap_year(self):
        self.assertEqual(bucket_bounds(date(2028, 2, 15), "month"),
                         (date(2028, 2, 1), date(2028, 2, 29)))

    def test_month_december_rollover(self):
        self.assertEqual(bucket_bounds(date(2026, 12, 31), "month"),
                         (date(2026, 12, 1), date(2026, 12, 31)))

    def test_empty_range_fills_missing_buckets(self):
        period = DateRange.parse("2026-12-29", "2027-01-02")
        total, buckets = rollup([], period, "day")
        self.assertEqual(total, Totals())
        self.assertEqual(len(buckets), 5)
        self.assertTrue(all(b.totals.score_pct is None for b in buckets))

    def test_partial_week_edges_are_clamped(self):
        _, buckets = rollup([], DateRange.parse("2026-12-30", "2027-01-07"), "week")
        self.assertEqual([(b.start.isoformat(), b.end.isoformat()) for b in buckets],
                         [("2026-12-30","2027-01-03"),("2027-01-04","2027-01-07")])

    def test_invalid_group(self):
        with self.assertRaises(ValueError):
            rollup([], DateRange.recent(7), "year")

    def test_missing_comparison_and_duration_format(self):
        self.assertIsNone(change_points(75, None))
        self.assertAlmostEqual(change_points(75.5, 60), 15.5)
        self.assertEqual(compact_duration(3661000), "1h 01m")
        self.assertEqual(compact_duration(63000), "1m 03s")
        self.assertEqual(compact_duration(5000), "5s")


class AnalyticsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.store = HistoryStore(Path(self.temp.name) / "history.sqlite3")

    def tearDown(self):
        self.temp.cleanup()

    def write(self, day, states, *, complete=True):
        tracker = SessionTracker(self.store, 0,
            wall_time=datetime.fromisoformat(day + "T12:00:00").replace(tzinfo=timezone.utc))
        for i, state in enumerate(states):
            if state == "excluded":
                tracker.observe(i*.5, excluded="calibration")
            elif state == "unknown":
                tracker.observe(i*.5)
            elif state == "ml":
                tracker.observe(i*.5, State.GOOD, "ML model")
            elif state == "fallback":
                tracker.observe(i*.5, State.SLOUCH, "Rule fallback")
            elif state == "good":
                tracker.observe(i*.5, State.GOOD, "Rule-based")
            else:
                tracker.observe(i*.5, State.SLOUCH, "Rule-based")
        if complete:
            tracker.finish(len(states)*.5, "stopped")
        else:
            tracker.observe(len(states)*.5)
            tracker.flush()

    def test_date_filter_and_previous_period(self):
        self.write("2026-12-20", ["good"])
        self.write("2026-12-24", ["slouch", "good"])
        self.write("2026-12-30", ["good", "good"])
        self.write("2026-12-31", ["slouch"])
        self.write("2026-12-26", ["slouch"], complete=False)
        result = load_dashboard(self.store, DateRange.parse("2026-12-24","2026-12-30"))
        self.assertEqual(result.totals.session_count, 2)
        self.assertEqual(result.totals.elapsed_ms, 2000)
        self.assertEqual(result.totals.score_pct, 75)
        self.assertEqual(result.previous.score_pct, 100)
        self.assertEqual(result.previous.session_count, 1)
        self.assertEqual(len(result.buckets), 7)
        self.assertEqual(result.buckets[2].totals.session_count, 0)  # incomplete excluded

    def test_weighted_score_not_mean_of_days(self):
        self.write("2026-12-01", ["good"])
        self.write("2026-12-02", ["slouch"] * 3)
        result = load_dashboard(self.store, DateRange.parse("2026-12-01","2026-12-31"), "month")
        self.assertEqual(result.totals.score_pct, 25)
        self.assertEqual(result.buckets[0].totals.score_pct, 25)

    def test_coverage_exclusion_and_detector_provenance(self):
        self.write("2026-12-30", ["good","ml","fallback","unknown","excluded"])
        t = load_dashboard(self.store, DateRange.parse("2026-12-30","2026-12-30")).totals
        self.assertEqual(t.classified_ms, 1500)
        self.assertEqual(t.excluded_ms, 500)
        self.assertEqual(t.rule_ms, 500)
        self.assertEqual(t.ml_ms, 500)
        self.assertEqual(t.fallback_ms, 500)
        self.assertEqual(t.coverage_pct, 75)

    def test_zero_classified_undefined_score(self):
        self.write("2026-12-30", ["unknown"])
        t = load_dashboard(self.store, DateRange.parse("2026-12-30","2026-12-30")).totals
        self.assertIsNone(t.score_pct)
        self.assertEqual(t.coverage_pct, 0)

    def test_week_and_month_preserve_totals(self):
        self.write("2026-12-31", ["good", "slouch"])
        self.write("2027-01-01", ["good"])
        p = DateRange.parse("2026-12-30","2027-01-03")
        day = load_dashboard(self.store, p, "day")
        week = load_dashboard(self.store, p, "week")
        month = load_dashboard(self.store, p, "month")
        self.assertEqual(day.totals, week.totals)
        self.assertEqual(week.totals, month.totals)
        self.assertEqual(len(day.buckets), 5)
        self.assertEqual(len(week.buckets), 1)
        self.assertEqual(len(month.buckets), 2)

    def test_overdense_grouping_rejected(self):
        with self.assertRaisesRegex(ValueError, "Too many chart"):
            load_dashboard(self.store, DateRange.parse("2025-01-01","2026-12-31"), "day")
        self.assertEqual(len(load_dashboard(self.store, DateRange.parse("2025-01-01","2026-12-31"), "month").buckets), 24)

    def test_chart_empty_both_themes(self):
        data = load_dashboard(self.store, DateRange.parse("2026-12-01","2026-12-07"))
        for theme in ("Dark", "Light"):
            fig = build_figure(data, theme)
            FigureCanvasAgg(fig).draw()
            self.assertEqual(len(fig.axes), 2)
            self.assertEqual(len(fig.axes[0].lines), 0)
            self.assertEqual(len(fig.axes[1].patches), 0)
            fig.clear()

    def test_chart_gaps_and_stack_preserve_data(self):
        self.write("2026-12-01", ["good","slouch"])
        self.write("2026-12-03", ["good"])
        data = load_dashboard(self.store, DateRange.parse("2026-12-01","2026-12-03"))
        fig = build_figure(data, "Dark")
        FigureCanvasAgg(fig).draw()
        y = fig.axes[0].lines[0].get_ydata()
        self.assertEqual(y[0], 50)
        self.assertTrue(math.isnan(y[1]))
        self.assertEqual(y[2], 100)
        self.assertAlmostEqual(sum(p.get_height() for p in fig.axes[1].patches), data.totals.elapsed_ms / 60000)
        fig.clear()


class ThemeTests(unittest.TestCase):
    def test_preference_roundtrip_and_default(self):
        with tempfile.TemporaryDirectory() as temp, patch.dict("os.environ", {"POSTUREAI_HOME": temp}):
            self.assertEqual(load_theme(), "Dark")
            save_theme("Light")
            self.assertEqual(load_theme(), "Light")
            self.assertEqual(json.loads(preference_path().read_text()), {"theme":"Light"})
            save_theme("Dark")
            self.assertEqual(load_theme(), "Dark")

    def test_malformed_preference_is_safe(self):
        with tempfile.TemporaryDirectory() as temp, patch.dict("os.environ", {"POSTUREAI_HOME": temp}):
            for bad in ("oops", "[]", '{"theme":[]}', '{"theme":"invalid"}'):
                preference_path().write_text(bad)
                self.assertEqual(load_theme(), "Dark")


if __name__ == "__main__":
    unittest.main()
