"""Day 6: verify grouped evaluation and benchmark contracts without a webcam."""
import csv
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from posture_ai.benchmarking import (
    benchmark_capture, benchmark_components, latency_summary, measure_loop, write_benchmark,
)
from posture_ai.dataset import read_rows
from posture_ai.engine import Metrics
from posture_ai.evaluation import demo_dataset, evaluation_result, write_evaluation


class EvaluationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = evaluation_result(demo=True)

    def test_demo_is_reproducible_and_labeled(self):
        with tempfile.TemporaryDirectory() as folder:
            a, b = Path(folder) / "a.csv", Path(folder) / "b.csv"
            demo_dataset(a)
            demo_dataset(b)
            self.assertEqual(a.read_bytes(), b.read_bytes())
            rows = list(read_rows(a))
            self.assertEqual(len(rows), 480)
            self.assertEqual(len({row[0] for row in rows}), 8)
            self.assertEqual({row[1] for row in rows}, {"upright", "slouch"})

    def test_heldout_counts_and_privacy(self):
        result = self.result
        self.assertTrue(result["data_origin"].startswith("SYNTHETIC"))
        self.assertFalse(result["deployment_changed"])
        self.assertEqual(result["train_sessions_count"] + result["test_sessions_count"], 8)
        self.assertEqual(result["train_samples"] + result["test_samples"], 480)
        self.assertNotIn("train_sessions", result)
        self.assertNotIn("test_sessions", result)
        self.assertNotIn("demo-0", json.dumps(result))

    def test_baselines_have_identical_test_support(self):
        r = self.result
        self.assertEqual(set(r["baselines"]), {"training_majority", "fixed_ratio_single_frame"})
        for metrics in [r, *r["baselines"].values()]:
            self.assertEqual(sum(sum(row) for row in metrics["confusion_matrix"]), r["test_samples"])
            self.assertGreaterEqual(metrics["macro_f1"], 0)
            self.assertLessEqual(metrics["macro_f1"], 1)

    def test_confidence_coverage(self):
        r = self.result
        gate = r["confidence_gate"]
        self.assertAlmostEqual(gate["coverage"], gate["covered_samples"] / r["test_samples"])
        self.assertGreaterEqual(gate["coverage"], 0)
        self.assertLessEqual(gate["coverage"], 1)
        if gate["covered_samples"] == 0:
            self.assertIsNone(gate["macro_f1_covered_only"])

    def test_html_csv_and_json(self):
        with tempfile.TemporaryDirectory() as folder:
            directory = write_evaluation(self.result, folder)
            html = (directory / "evaluation.html").read_text(encoding="utf-8")
            self.assertIn("SYNTHETIC DEMO", html)
            self.assertIn("Confusion matrix", html)
            self.assertIn("Precision", html)
            self.assertNotIn("<script", html)
            self.assertNotIn("demo-0", html)
            self.assertEqual(json.loads((directory / "metrics.json").read_text(encoding="utf-8")), self.result)
            with (directory / "confusion_matrix.csv").open(newline="", encoding="utf-8") as handle:
                rows = list(csv.reader(handle))
            self.assertEqual(rows[0], ["true/predicted", *self.result["label_order"]])
            self.assertEqual([list(map(int, row[1:])) for row in rows[1:]], self.result["confusion_matrix"])

    def test_deployed_model_is_not_overwritten(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict("os.environ", {"POSTUREAI_HOME": folder}):
            model = Path(folder) / "posture_model_v1.joblib"
            model.write_bytes(b"existing model sentinel")
            result = evaluation_result(demo=True)
            self.assertFalse(result["deployment_changed"])
            self.assertEqual(model.read_bytes(), b"existing model sentinel")
            self.assertEqual(list(Path(folder).iterdir()), [model])

    def test_exclusive_source_validation(self):
        with self.assertRaises(ValueError):
            evaluation_result()
        with self.assertRaises(ValueError):
            evaluation_result(Path("x.csv"), demo=True)

    def test_recorded_data_path(self):
        # Test routing/report semantics with a generated fixture, not actual posture.
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "fixture.csv"
            demo_dataset(path)
            result = evaluation_result(path)
            self.assertEqual(result["data_origin"], "User-supplied labeled features (provenance not verified)")
            self.assertEqual(result["test_samples"], self.result["test_samples"])


class FakeCapture:
    def __init__(self, fail_at=None):
        self.fail_at = fail_at
        self.count = 0
        self.released = False

    def read(self):
        self.count += 1
        return (False, None) if self.count == self.fail_at else (True, np.zeros((48, 64, 3)))

    def release(self):
        self.released = True


class FakeTracker:
    def __init__(self):
        self.count = 0
        self.closed = False

    def process(self, frame, show_landmarks=True):
        assert not show_landmarks
        self.count += 1
        if self.count % 2:
            return frame, Metrics(.4, (0, 0), (0, 1)), (.4, 0, .5, 0, 0, 0)
        return frame, None, None

    def close(self):
        self.closed = True


class BenchmarkTests(unittest.TestCase):
    def test_latency_units_and_percentiles(self):
        result = latency_summary([1_000_000, 2_000_000, 3_000_000])
        self.assertEqual(result["mean_ms"], 2)
        self.assertEqual(result["median_ms"], 2)
        self.assertAlmostEqual(result["p95_ms"], 2.9)
        with self.assertRaises(ValueError):
            latency_summary([])

    def test_warmup_excluded_from_count(self):
        called = []
        result = measure_loop(called.append, 7, 3)
        self.assertEqual(called, list(range(10)))
        self.assertEqual(result["samples"], 7)
        self.assertGreater(result["operations_per_second"], 0)

    def test_component_benchmark_no_fake_fps(self):
        result = benchmark_components(10, 2)
        self.assertEqual(result["mode"], "component_microbenchmark")
        self.assertEqual(result["timings"]["geometry_and_rule"]["samples"], 10)
        self.assertNotIn("measured_pipeline_fps", result)
        self.assertIsNone(result["model"])

    def test_optional_model_benchmark(self):
        class Predictor:
            name = "fixture"
            def upright_probability(self, features):
                return .9
        result = benchmark_components(5, 2, Predictor())
        self.assertEqual(result["timings"]["local_model_probability"]["samples"], 5)

    def test_invalid_counts(self):
        for samples, warmup in ((0, 1), (5001, 1), (1, -1), (1, 501)):
            with self.subTest(samples=samples, warmup=warmup), self.assertRaises(ValueError):
                benchmark_components(samples, warmup)

    def test_camera_measurement_mock_and_cleanup(self):
        capture, tracker = FakeCapture(), FakeTracker()
        r = benchmark_capture(capture, tracker, 4, 2)
        self.assertEqual(capture.count, 6)
        self.assertEqual(r["valid_pose_frames"], 2)
        self.assertEqual(r["valid_pose_fraction"], .5)
        self.assertGreater(r["measured_pipeline_fps"], 0)
        self.assertEqual(r["timings"]["pose_processing"]["samples"], 4)
        self.assertEqual((r["width"], r["height"]), (64, 48))
        self.assertTrue(tracker.closed and capture.released)

    def test_camera_cleanup_on_frame_failure(self):
        capture, tracker = FakeCapture(fail_at=2), FakeTracker()
        with self.assertRaisesRegex(RuntimeError, "frame"):
            benchmark_capture(capture, tracker, 4, 1)
        self.assertTrue(tracker.closed and capture.released)

    def test_benchmark_file_is_aggregate(self):
        with tempfile.TemporaryDirectory() as folder:
            result = benchmark_components(5, 1)
            path = write_benchmark(result, folder)
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), result)
            self.assertEqual(path.suffix, ".json")


if __name__ == "__main__":
    unittest.main()
