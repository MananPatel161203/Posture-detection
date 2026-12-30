"""Synthetic fixture tests only; no real posture accuracy claims."""
import csv
import json
import math
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from posture_ai.dataset import HEADER, Recorder, append_sample, read_rows, dataset_path
from posture_ai.engine import Point, PostureEngine, State
from posture_ai.features import FEATURE_NAMES, extract_features, validate_features
from posture_ai.ml import HybridDetector, Predictor, prepare_dataset, train

SAMPLE = (.4, .01, .5, .01, -.01, -.2)


class FeatureTests(unittest.TestCase):
    def setUp(self):
        self.points = (Point(.40, .25), Point(.60, .25),
                       Point(.30, .45), Point(.70, .45))
        self.z = (-.1, -.1, 0, 0)

    def test_feature_order_and_values(self):
        values = extract_features(self.points, self.z, 640, 480)
        self.assertEqual(len(values), len(FEATURE_NAMES))
        for result, expected in zip(values, (.375, 0, .5, 0, 0, -.25)):
            self.assertAlmostEqual(result, expected)

    def test_same_aspect_resolution_invariance(self):
        self.assertEqual(extract_features(self.points, self.z, 640, 480),
                         extract_features(self.points, self.z, 1280, 960))

    def test_invalid_pose_or_depth(self):
        self.assertIsNone(extract_features(self.points, (0, 0, 0, math.nan), 640, 480))
        p = (Point(.4, .25, .01), *self.points[1:])
        self.assertIsNone(extract_features(p, self.z, 640, 480))

    def test_invalid_vector(self):
        self.assertIsNone(validate_features(None))
        self.assertIsNone(validate_features([1, 2]))
        self.assertIsNone(validate_features((.4, math.inf, .5, 0, 0, 0)))
        self.assertIsNone(validate_features((0, .1, .5, 0, 0, 0)))


class DatasetTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "data.csv"

    def tearDown(self):
        self.temp.cleanup()

    def test_path_can_be_overridden_for_local_testing(self):
        with patch.dict("os.environ", {"POSTUREAI_HOME": self.temp.name}):
            self.assertEqual(dataset_path().parent, Path(self.temp.name))

    def test_round_trip(self):
        append_sample(self.path, "session-1", "upright", SAMPLE)
        append_sample(self.path, "session-1", "slouch", SAMPLE)
        rows = list(read_rows(self.path))
        self.assertEqual(rows, [("session-1", "upright", SAMPLE), ("session-1", "slouch", SAMPLE)])
        with self.path.open() as handle:
            self.assertEqual(tuple(next(csv.reader(handle))), HEADER)

    def test_invalid_rows_rejected(self):
        with self.assertRaises(ValueError):
            append_sample(self.path, "s1", "automatic", SAMPLE)
        self.assertFalse(self.path.exists())
        self.path.write_text("broken,header\n", encoding="utf-8")
        with self.assertRaises(ValueError):
            append_sample(self.path, "s1", "upright", SAMPLE)
        with self.assertRaises(ValueError):
            list(read_rows(self.path))

    def test_recorder_requires_session(self):
        recorder = Recorder(self.path)
        with self.assertRaises(ValueError):
            recorder.start("upright")

    def test_recording_interval_and_cap(self):
        recorder = Recorder(self.path, interval=.25, target=2)
        recorder.new_session()
        recorder.start("upright")
        self.assertFalse(recorder.observe(None, 0))
        self.assertTrue(recorder.observe(SAMPLE, 0))
        self.assertFalse(recorder.observe(SAMPLE, .1))
        self.assertTrue(recorder.observe(SAMPLE, .25))
        self.assertIsNone(recorder.label)
        recorder.start("upright")
        self.assertFalse(recorder.observe(SAMPLE, 1))
        self.assertEqual(len(list(read_rows(self.path))), 2)

    def test_distinct_sessions_and_both_labels(self):
        recorder = Recorder(self.path, target=1)
        recorder.new_session()
        first = recorder.session
        recorder.start("upright")
        recorder.observe(SAMPLE, 0)
        recorder.start("slouch")
        recorder.observe(SAMPLE, 1)
        recorder.new_session()
        self.assertNotEqual(first, recorder.session)
        self.assertEqual(recorder.counts["upright"], 0)
        recorder.start("upright")
        recorder.observe(SAMPLE, 2)
        rows = list(read_rows(self.path))
        self.assertEqual(rows[0][0], rows[1][0])
        self.assertNotEqual(rows[1][0], rows[2][0])


class TrainingTests(unittest.TestCase):
    def test_insufficient_complete_sessions(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "data.csv"
            append_sample(path, "single", "upright", SAMPLE)
            with self.assertRaisesRegex(ValueError, "complete sessions"):
                prepare_dataset(path)

    def test_train_evaluate_save_and_load(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            dataset = root / "synthetic.csv"
            for group in range(5):
                for label, base in (("upright", .4), ("slouch", .19)):
                    for i in range(20):
                        values = (base + group * .002 + i * .0001, .01, .5, .01, -.01, -.2)
                        append_sample(dataset, f"session-{group}", label, values)
            append_sample(dataset, "incomplete", "slouch", SAMPLE)
            artifact, report = root / "model.joblib", root / "report.json"
            result = train(dataset, artifact, report)
            self.assertFalse(set(result["train_sessions"]) & set(result["test_sessions"]))
            self.assertEqual(result["train_samples"] + result["test_samples"], 200)
            self.assertEqual(result["excluded_incomplete_sessions"], 1)
            self.assertEqual(set(result["candidate_training_cv"]), {"logistic_regression", "random_forest"})
            self.assertEqual(sum(sum(r) for r in result["confusion_matrix"]), result["test_samples"])
            self.assertGreaterEqual(result["macro_f1"], 0)
            self.assertLessEqual(result["macro_f1"], 1)
            self.assertEqual(json.loads(report.read_text())["model"], result["model"])
            loaded = Predictor.load(artifact)
            probability = loaded.upright_probability(SAMPLE)
            self.assertTrue(0 <= probability <= 1)

    def test_incompatible_artifact(self):
        with self.assertRaisesRegex(ValueError, "schema"):
            Predictor({"schema": -1})


class FakePredictor:
    def __init__(self, probability):
        self.probability = probability
    def upright_probability(self, values):
        return self.probability


class HybridTests(unittest.TestCase):
    def test_missing_model_uses_rule(self):
        detector = HybridDetector(PostureEngine())
        decision = detector.update(.4, SAMPLE, 0, True)
        self.assertEqual(decision.source, "Rule fallback")
        for i in range(1, 5):
            decision = detector.update(.4, SAMPLE, i * .2, True)
        self.assertEqual(decision.state, State.GOOD)

    def test_low_confidence_falls_back(self):
        detector = HybridDetector(PostureEngine(), FakePredictor(.5))
        decision = detector.update(.4, SAMPLE, 0, True)
        self.assertEqual(decision.source, "Rule fallback")
        self.assertEqual(decision.probability_upright, .5)

    def test_high_confidence_ml_is_temporally_filtered(self):
        detector = HybridDetector(PostureEngine(), FakePredictor(.02))
        self.assertEqual(detector.update(.4, SAMPLE, 0, True).state, State.CHECKING)
        for i in range(1, 8):
            decision = detector.update(.4, SAMPLE, i * .2, True)
        self.assertEqual(decision.state, State.SLOUCH)
        self.assertEqual(decision.source, "ML model")
        self.assertEqual(detector.update(None, None, 2, True).state, State.UNKNOWN)

    def test_model_switch_off_restores_rule(self):
        detector = HybridDetector(PostureEngine(), FakePredictor(.01))
        self.assertEqual(detector.update(.4, SAMPLE, 0, False).source, "Rule-based")

    def test_prediction_error_disables_model(self):
        class Broken:
            def upright_probability(self, values):
                raise RuntimeError("test failure")
        detector = HybridDetector(PostureEngine(), Broken())
        with self.assertLogs("posture_ai.ml", level="ERROR"):
            result = detector.update(.4, SAMPLE, 0, True)
        self.assertEqual(result.source, "Rule fallback")
        self.assertIsNone(detector.predictor)


if __name__ == "__main__":
    unittest.main()
