"""Measure CPU pipeline latency and optional live-pose throughput, locally."""
import json
import platform
import time
from datetime import datetime, timezone
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from tempfile import mkdtemp

import numpy as np

from .dataset import data_dir
from .engine import Point, PostureEngine, measure
from .features import extract_features
from .ml import HybridDetector


def environment():
    packages = {}
    for package in ("numpy", "scikit-learn", "mediapipe", "opencv-contrib-python"):
        try:
            packages[package] = version(package)
        except PackageNotFoundError:
            packages[package] = None
    return {"os": platform.system(), "machine": platform.machine(),
            "python": platform.python_version(), "packages": packages}


def latency_summary(samples_ns):
    if not samples_ns or any(value < 0 for value in samples_ns):
        raise ValueError("Need nonnegative timing samples.")
    ms = np.asarray(samples_ns, dtype=float) / 1e6
    return {"samples": len(ms), "mean_ms": float(ms.mean()),
            "median_ms": float(np.median(ms)), "p95_ms": float(np.percentile(ms, 95)),
            "min_ms": float(ms.min()), "max_ms": float(ms.max())}


def validate_counts(samples, warmup):
    if not 1 <= samples <= 5000 or not 0 <= warmup <= 500:
        raise ValueError("Samples must be 1–5000; warmup must be 0–500.")


def measure_loop(operation, samples, warmup):
    validate_counts(samples, warmup)
    for i in range(warmup):
        operation(i)
    timings = []
    start = time.perf_counter_ns()
    for i in range(warmup, warmup + samples):
        before = time.perf_counter_ns()
        operation(i)
        timings.append(time.perf_counter_ns() - before)
    elapsed = (time.perf_counter_ns() - start) / 1e9
    return {**latency_summary(timings), "elapsed_seconds": elapsed,
            "operations_per_second": samples / elapsed if elapsed > 0 else None}


def benchmark_components(samples=300, warmup=20, predictor=None):
    """Synthetic landmarks only; no camera or MediaPipe model in this test."""
    validate_counts(samples, warmup)
    detector = HybridDetector(PostureEngine(), predictor)
    points = (Point(.4, .25), Point(.6, .25), Point(.3, .45), Point(.7, .45))
    depths = (-.1, -.1, 0., 0.)
    features = extract_features(points, depths, 640, 480)

    def geometry(i):
        # Use two valid landmark arrangements rather than timing a constant result.
        ears = (Point(.4, .33), Point(.6, .33)) if i % 2 else points[:2]
        sample = (*ears, *points[2:])
        metric = measure(*sample, 640, 480)
        vector = extract_features(sample, depths, 640, 480)
        detector.update(metric.ratio, vector, i / 30, False)

    results = {"geometry_and_rule": measure_loop(geometry, samples, warmup)}
    if predictor is not None:
        results["local_model_probability"] = measure_loop(
            lambda _: predictor.upright_probability(features), samples, warmup
        )
    return {"mode": "component_microbenchmark", "scope": "Synthetic landmark geometry, features and rule engine; optional actual local model probability. Not webcam FPS or pose-model inference.",
            "warmup": warmup, "model": predictor.name if predictor is not None else None,
            "timings": results, "environment": environment(),
            "created_utc": datetime.now(timezone.utc).isoformat()}


def benchmark_capture(capture, tracker, samples, warmup, predictor=None):
    """Capture + MediaPipe process + detector, excluding GUI rendering and DB writes."""
    validate_counts(samples, warmup)
    detector = HybridDetector(PostureEngine(), predictor)
    frame_times, pose_times = [], []
    valid = 0
    width = height = None
    elapsed_start = None
    try:
        for i in range(warmup + samples):
            if i == warmup:
                elapsed_start = time.perf_counter_ns()
            start = time.perf_counter_ns()
            ok, frame = capture.read()
            if not ok or frame is None:
                raise RuntimeError("Camera frame could not be read; no complete benchmark produced.")
            pose_start = time.perf_counter_ns()
            _, metric, features = tracker.process(frame, show_landmarks=False)
            pose_elapsed = time.perf_counter_ns() - pose_start
            detector.update(metric.ratio if metric else None, features, time.monotonic(), predictor is not None)
            end = time.perf_counter_ns()
            if i >= warmup:
                if predictor is not None and detector.predictor is None:
                    raise RuntimeError("ML prediction failed during webcam benchmark.")
                frame_times.append(end - start)
                pose_times.append(pose_elapsed)
                valid += int(metric is not None and features is not None)
                height, width = frame.shape[:2]
        elapsed = (time.perf_counter_ns() - elapsed_start) / 1e9
        return {"mode": "live_camera_pipeline", "scope": "Camera read + MediaPipe pose processing + detector; excludes desktop drawing, display, database and sound.",
                "warmup": warmup, "model": predictor.name if predictor is not None else None,
                "width": width, "height": height, "valid_pose_frames": valid,
                "valid_pose_fraction": valid / samples, "elapsed_seconds": elapsed,
                "measured_pipeline_fps": samples / elapsed if elapsed > 0 else None,
                "timings": {"end_to_end_frame": latency_summary(frame_times),
                            "pose_processing": latency_summary(pose_times)},
                "environment": environment(), "created_utc": datetime.now(timezone.utc).isoformat()}
    finally:
        try:
            tracker.close()
        finally:
            capture.release()


def benchmark_camera(index=0, samples=120, warmup=20, predictor=None):
    validate_counts(samples, warmup)
    # Optional dependencies are imported only when the user explicitly opens a camera.
    import cv2
    from .vision import PoseTracker
    capture = cv2.VideoCapture(index)
    if not capture.isOpened():
        capture.release()
        raise RuntimeError("Camera unavailable; close other camera applications and try again.")
    try:
        tracker = PoseTracker()
    except Exception:
        capture.release()
        raise
    return benchmark_capture(capture, tracker, samples, warmup, predictor)


def write_benchmark(result, root=None):
    root = Path(root) if root is not None else data_dir() / "benchmarks"
    root.mkdir(parents=True, exist_ok=True)
    folder = Path(mkdtemp(prefix="benchmark-", dir=root))
    target = folder / "benchmark.json"
    target.write_text(json.dumps(result, indent=2, allow_nan=False), encoding="utf-8")
    return target
