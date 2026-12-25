# PostureAI

A real-time webcam posture monitor built with Python, OpenCV, MediaPipe and CustomTkinter. This upgrade separates pose tracking, posture measurement, calibration, classification, alerts and the desktop interface.

## Day 1 features

- Live webcam preview and optional pose landmarks.
- Personalized five-second calibration and reset.
- Pixel-space ear-to-shoulder ratio with confidence and framing checks.
- Median smoothing, sustained-state detection and separate recovery threshold.
- Non-blocking Windows sound alerts with a two-second cooldown.
- Start and stop controls release camera and pose-model resources.
- Local camera processing; this version does not record or save frames.

## Start on Windows

Use 64-bit Python 3.11 (recommended for this pinned dependency set) and VS Code. No virtual environment is required for this setup.

Open the folder containing `posture_detector.py` in VS Code and open Terminal.

```powershell
python --version
python -m pip --version
python -m pip install -r requirements.txt
python posture_detector.py
```

Select the same Python interpreter in VS Code using **Ctrl+Shift+P → Python: Select Interpreter**. If your default `python` is not 3.11, use `py -3.11` instead of `python` for both installation and launching, after installing Python 3.11.

MediaPipe 0.10.21 is intentionally pinned because this application uses the legacy `mp.solutions.pose` API. Both OpenCV packages provide the same `cv2` namespace; if your existing interpreter has conflicting OpenCV installations, inspect `python -m pip list` first. If you decide to remove conflicting OpenCV packages, note that it may affect other projects in that interpreter. Then reinstall from requirements. Verify imports with:

```powershell
python -c "import cv2, mediapipe as mp, customtkinter; print(cv2.__version__, mp.__version__, hasattr(mp, 'solutions'))"
```

The final value should be True. If the camera is unavailable, close Teams/Zoom and check Windows Settings → Privacy & security → Camera.

## Use

1. Start camera, then face it with both ears and shoulders visible.
2. Sit comfortably upright and press **Calibrate posture**.
3. Hold the position for five seconds. If landmarks disappear, collection restarts.
4. Change posture briefly and gradually. The app requires sustained evidence to classify a slouch, rather than reacting immediately.
5. Stop camera when finished. Calibration remains in memory until the app closes or calibration is reset. Recalibrate after changing camera position.

## How it works

The vision adapter gets four MediaPipe landmarks: left/right ears and shoulders. Their normalized coordinates are converted to pixels using the actual image dimensions. The ratio is vertical distance between the midpoints divided by shoulder span. The engine rejects low-confidence, out-of-frame or unsuitable estimates and smooths the last five valid measurements.

Personalized thresholds use 80% (enter slouch) and 90% (recover) of the median upright baseline. Before calibration, the provisional threshold is 26.25%: an approximate conversion of the previous normalized ratio threshold of 35% at a 4:3 aspect ratio. Recovery uses 29%. Sustained low evidence is required for one second and recovery for half a second. These are engineering defaults, not validated clinical thresholds. Calibration is recommended because angle, camera perspective and body proportions affect measurements.

This heuristic primarily estimates changes in frontal seated posture. It cannot reliably determine spine curvature, detect every type of slouch, or diagnose a condition. The Day 1 detector is not a trained custom classifier: MediaPipe provides pretrained landmark estimation and the classification layer is deterministic.

## Structure

```text
posture_detector.py    # application entry point
posture_ai/
  __init__.py
  engine.py            # pure geometry, calibration, classification, alerts
  vision.py            # OpenCV + MediaPipe adapter
  ui.py                # desktop GUI and camera lifecycle
tests/
  test_engine.py       # dependency-free automated tests
assets/                # add genuine application screenshots here
requirements.txt
DAY1_SETUP.md
DAY1_CHANGELOG.md
TEST_REPORT.md
```

## Automated tests

```powershell
python -m unittest discover -s tests -v
```

Tests do not require a webcam or third-party libraries. Run the manual webcam checklist in DAY1_SETUP.md before calling this a verified Windows release.

## Roadmap

- Day 2: labeled landmark data, baseline model and evaluated ML classifier.
- Day 3: SQLite sessions and posture event aggregation.
- Day 4: analytics dashboard.
- Day 5: REST API and reporting.
- Day 6: integration tests, performance benchmarks and Windows packaging.
- Day 7: documentation, demo and portfolio launch.

Author: Manan Patel
