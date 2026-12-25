import unittest

from posture_ai.engine import (
    AlertGate, Calibration, Point, PostureEngine, State, Thresholds, measure
)


class GeometryTests(unittest.TestCase):
    def setUp(self):
        self.points = (Point(.40, .25), Point(.60, .25),
                       Point(.30, .45), Point(.70, .45))

    def test_pixels_not_normalized_coordinates(self):
        result = measure(*self.points, 640, 480)
        self.assertAlmostEqual(result.ratio, .375)
        self.assertEqual(result.ear_center, (320.0, 120.0))
        self.assertEqual(result.shoulder_center, (320.0, 216.0))

    def test_resolution_invariance_same_aspect(self):
        self.assertAlmostEqual(measure(*self.points, 640, 480).ratio,
                               measure(*self.points, 1280, 960).ratio)

    def test_low_visibility(self):
        self.assertIsNone(measure(Point(.4, .25, .1), *self.points[1:], 640, 480))

    def test_nonfinite_or_out_of_frame(self):
        for point in (Point(float("nan"), .25), Point(-.1, .25), Point(.4, .25, float("inf"))):
            self.assertIsNone(measure(point, *self.points[1:], 640, 480))

    def test_small_shoulder_span(self):
        self.assertIsNone(measure(*self.points[:2], Point(.49, .45), Point(.51, .45), 640, 480))

    def test_extreme_shoulder_tilt(self):
        self.assertIsNone(measure(*self.points[:2], Point(.45, .35), Point(.55, .75), 640, 480))

    def test_ears_below_shoulders(self):
        self.assertIsNone(measure(Point(.4, .8), Point(.6, .8), *self.points[2:], 640, 480))

    def test_invalid_dimensions(self):
        self.assertIsNone(measure(*self.points, 0, 480))


class ThresholdTests(unittest.TestCase):
    def test_baseline(self):
        thresholds = Thresholds.from_baseline(.40)
        self.assertAlmostEqual(thresholds.enter, .32)
        self.assertAlmostEqual(thresholds.exit, .36)

    def test_invalid_thresholds(self):
        for a, b in ((0, .2), (.4, .3), (.3, .3), (float("nan"), .5)):
            with self.assertRaises(ValueError):
                Thresholds(a, b)


class CalibrationTests(unittest.TestCase):
    def test_stable_samples(self):
        calibration = Calibration(0)
        for i in range(26):
            calibration.add(.4 + (i % 3 - 1) * .01, i / 5)
        result = calibration.finish(5)
        self.assertIsNotNone(result)
        self.assertAlmostEqual(result.enter, .32, places=2)

    def test_too_early(self):
        calibration = Calibration(0)
        for i in range(15):
            calibration.add(.4, i / 10)
        self.assertIsNone(calibration.finish(1.4))

    def test_not_enough_samples(self):
        calibration = Calibration(0)
        for i in range(11):
            calibration.add(.4, i / 2)
        self.assertIsNone(calibration.finish(5))

    def test_unstable_samples(self):
        calibration = Calibration(0)
        for i, value in enumerate([.2] * 9 + [.4] * 8 + [.6] * 9):
            calibration.add(value, i / 5)
        with self.assertRaises(ValueError):
            calibration.finish(5)

    def test_missing_pose_resets_calibration(self):
        calibration = Calibration(0)
        calibration.add(.4, 0)
        calibration.add(None, 1)
        self.assertEqual(calibration.samples, [])
        self.assertEqual(calibration.progress(1), 0)

    def test_gap_resets_calibration(self):
        calibration = Calibration(0)
        calibration.add(.4, 0)
        calibration.add(.4, 1)
        self.assertEqual(len(calibration.samples), 1)
        self.assertEqual(calibration.progress(1), 0)

    def test_stale_samples_cannot_finish(self):
        calibration = Calibration(0)
        for i in range(21):
            calibration.add(.4, i / 5)
        self.assertIsNone(calibration.finish(5))


class EngineTests(unittest.TestCase):
    def setUp(self):
        self.engine = PostureEngine(Thresholds(.30, .35))

    def feed(self, value, start, count, step=.2):
        for i in range(count):
            state = self.engine.update(value, start + i * step)
        return state

    def test_initial_sustained_good(self):
        self.assertEqual(self.engine.update(.4, 0), State.CHECKING)
        self.assertEqual(self.feed(.4, .2, 4), State.GOOD)

    def test_one_frame_slouch_ignored(self):
        self.feed(.4, 0, 6)
        self.assertEqual(self.engine.update(.2, 1.2), State.GOOD)
        self.assertEqual(self.feed(.4, 1.4, 5), State.GOOD)

    def test_sustained_slouch_and_recovery(self):
        self.feed(.4, 0, 6)
        self.assertEqual(self.feed(.2, 1.2, 12), State.SLOUCH)
        self.assertEqual(self.feed(.32, 3.6, 10), State.SLOUCH)
        self.assertEqual(self.feed(.4, 5.6, 10), State.GOOD)

    def test_missing_pose_clears_status(self):
        self.feed(.2, 0, 10)
        self.assertEqual(self.engine.update(None, 2), State.UNKNOWN)
        self.assertIsNone(self.engine.smoothed_ratio)

    def test_long_frame_gap_resets_pending_decision(self):
        self.engine.update(.2, 0)
        self.assertEqual(self.engine.update(.2, 3), State.CHECKING)

    def test_non_finite_measurement(self):
        self.assertEqual(self.engine.update(float("inf"), 0), State.UNKNOWN)


class AlertTests(unittest.TestCase):
    def test_alert_cooldown_and_other_states(self):
        gate = AlertGate()
        self.assertFalse(gate.should_alert(State.GOOD, 0))
        self.assertTrue(gate.should_alert(State.SLOUCH, 0))
        self.assertFalse(gate.should_alert(State.SLOUCH, 1.99))
        self.assertTrue(gate.should_alert(State.SLOUCH, 2))
        self.assertFalse(gate.should_alert(State.UNKNOWN, 5))

    def test_disabled_alerts_do_not_consume_cooldown(self):
        gate = AlertGate()
        self.assertFalse(gate.should_alert(State.SLOUCH, 0, False))
        self.assertTrue(gate.should_alert(State.SLOUCH, 0, True))


if __name__ == "__main__":
    unittest.main()
