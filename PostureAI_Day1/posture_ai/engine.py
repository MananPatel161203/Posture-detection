"""Dependency-free geometry, calibration and temporal classification.

The output is a webcam framing-dependent posture estimate, not a medical
assessment. All timestamps passed to the engine use a monotonic clock.
"""
from dataclasses import dataclass
from enum import Enum
from math import hypot, isfinite
from statistics import median


class State(str, Enum):
    UNKNOWN = "NO RELIABLE POSE"
    CHECKING = "CHECKING POSTURE"
    GOOD = "GOOD POSTURE"
    SLOUCH = "SLOUCHING DETECTED"


@dataclass(frozen=True)
class Point:
    x: float
    y: float
    visibility: float = 1.0


@dataclass(frozen=True)
class Metrics:
    ratio: float
    ear_center: tuple[float, float]
    shoulder_center: tuple[float, float]


def measure(left_ear: Point, right_ear: Point, left_shoulder: Point,
            right_shoulder: Point, width: int, height: int,
            min_visibility: float = 0.6) -> Metrics | None:
    """Compute vertical ear-to-shoulder distance / shoulder width in pixels.

    Inputs are normalized landmarks. Return None for unreliable framing.
    Horizontal and vertical dimensions are scaled independently to pixels.
    The ratio is dimensionless; 0.30 means 30%, not a clinical threshold.
    """
    if width <= 0 or height <= 0:
        return None
    points = (left_ear, right_ear, left_shoulder, right_shoulder)
    if any(not all(map(isfinite, (p.x, p.y, p.visibility))) or
           p.visibility < min_visibility or not (0 <= p.x <= 1 and 0 <= p.y <= 1)
           for p in points):
        return None
    le, re, ls, rs = ((p.x * width, p.y * height) for p in points)
    span = hypot(ls[0] - rs[0], ls[1] - rs[1])
    # A severely tilted / side-on framing or tiny subject is unreliable.
    if span < width * .10 or abs(ls[0] - rs[0]) < span * .85:
        return None
    ear = ((le[0] + re[0]) / 2, (le[1] + re[1]) / 2)
    shoulder = ((ls[0] + rs[0]) / 2, (ls[1] + rs[1]) / 2)
    neck_height = shoulder[1] - ear[1]
    if neck_height <= 0:
        return None
    return Metrics(neck_height / span, ear, shoulder)


@dataclass(frozen=True)
class Thresholds:
    # Provisional default derived from legacy 35% normalized threshold
    # at 4:3 aspect ratio; calibration is recommended.
    enter: float = .2625
    exit: float = .29

    def __post_init__(self):
        if not (isfinite(self.enter) and isfinite(self.exit)
                and 0 < self.enter < self.exit):
            raise ValueError("Thresholds must be finite, positive and ordered.")

    @classmethod
    def from_baseline(cls, baseline: float):
        if not isfinite(baseline) or baseline <= 0:
            raise ValueError("Invalid calibration baseline.")
        return cls(baseline * .80, baseline * .90)


class Calibration:
    """Collect stable samples while a user sits comfortably upright."""
    duration = 5.0
    min_samples = 15
    max_relative_mad = .10
    max_gap = .75

    def __init__(self, started: float):
        self.started = started
        self.samples: list[float] = []
        self.last_valid: float | None = None

    def add(self, ratio: float | None, now: float) -> None:
        if ratio is None or not isfinite(ratio) or ratio <= 0:
            self.samples.clear()
            self.last_valid = None
            self.started = now
            return
        if self.last_valid is None:
            self.started = now
        elif now - self.last_valid > self.max_gap:
            self.samples.clear()
            self.started = now
        self.samples.append(ratio)
        self.last_valid = now

    def progress(self, now: float) -> float:
        return min(1.0, max(0.0, (now - self.started) / self.duration))

    def finish(self, now: float) -> Thresholds | None:
        if self.progress(now) < 1 or len(self.samples) < self.min_samples:
            return None
        if self.last_valid is None or now - self.last_valid > self.max_gap:
            return None
        baseline = median(self.samples)
        mad = median(abs(x - baseline) for x in self.samples)
        if mad / baseline > self.max_relative_mad:
            raise ValueError("Unstable calibration. Sit still and try again.")
        return Thresholds.from_baseline(baseline)


class PostureEngine:
    """Median smoothing, hysteresis, and time-based classification."""
    def __init__(self, thresholds: Thresholds | None = None,
                 slouch_delay: float = 1.0, recovery_delay: float = .5,
                 max_gap: float = .75):
        self.thresholds = thresholds or Thresholds()
        self.slouch_delay = slouch_delay
        self.recovery_delay = recovery_delay
        self.max_gap = max_gap
        self.reset()

    def reset(self) -> None:
        self.state = State.UNKNOWN
        self._samples: list[float] = []
        self._candidate: State | None = None
        self._since = 0.0
        self._last: float | None = None
        self.smoothed_ratio: float | None = None

    def update(self, ratio: float | None, now: float) -> State:
        if ratio is None or not isfinite(ratio) or ratio <= 0:
            self.reset()
            return self.state
        if self._last is not None and (now < self._last or now - self._last > self.max_gap):
            self.reset()
        self._last = now
        self._samples = (self._samples + [ratio])[-5:]
        self.smoothed_ratio = median(self._samples)
        value = self.smoothed_ratio
        if self.state == State.SLOUCH:
            target = State.GOOD if value >= self.thresholds.exit else State.SLOUCH
        elif self.state == State.GOOD:
            target = State.SLOUCH if value < self.thresholds.enter else State.GOOD
        else:
            target = State.SLOUCH if value < self.thresholds.enter else State.GOOD

        if self.state == State.UNKNOWN:
            self.state = State.CHECKING
        if target == self.state:
            self._candidate = None
            return self.state
        if target != self._candidate:
            self._candidate, self._since = target, now
        delay = self.slouch_delay if target == State.SLOUCH else self.recovery_delay
        if now - self._since >= delay:
            self.state, self._candidate = target, None
        return self.state


class AlertGate:
    """Rate-limit audio alerts without blocking the camera frame loop."""
    def __init__(self, cooldown: float = 2.0):
        self.cooldown = cooldown
        self.last_alert: float | None = None

    def should_alert(self, state: State, now: float, enabled: bool = True) -> bool:
        if state != State.SLOUCH or not enabled:
            return False
        if self.last_alert is None or now - self.last_alert >= self.cooldown:
            self.last_alert = now
            return True
        return False
