# PostureAI

Real-time webcam posture monitoring with Python, OpenCV, MediaPipe and a CustomTkinter desktop interface. The project now includes a reusable posture engine, personal calibration, labeled feature collection, and a supervised machine learning training pipeline.

## Features

- Real-time landmark tracking with a locally processed camera preview.
- Personalized calibration, confidence checks, smoothing and audio alerts.
- Manually labeled numeric feature collection for upright and slouched posture.
- Logistic regression and random forest comparison using session-grouped validation.
- Held-out-session model evaluation and optional live inference.
- Rule-based fallback when the model is missing, fails, or has an uncertain prediction.

## Setup

From the repository root, using Windows Python 3.11 (recommended):

```powershell
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python posture_detector.py
```

The camera tracker uses MediaPipe 0.10.21's legacy solutions API. The dependency file uses opencv-contrib-python and NumPy <2 to retain Day 1 compatibility; avoid conflicting OpenCV installations in the same interpreter.

## Train your own model

Start the camera and scroll the right control panel to Training data. Manually record both upright and slouch examples, ideally 30 valid samples each. Stop/start the camera to create new session IDs. Collect at least five complete sessions and more independent examples for reliable evaluation.

```powershell
python train_model.py --summary
python train_model.py
```

The pipeline extracts shoulder-relative neck distance, horizontal head offset, ear span, shoulder tilt, ear tilt and estimated relative head depth. Invalid poses are rejected. The CSV records numerical features, manually chosen labels and random session identifiers.

Whole sessions are held out from training. GroupKFold inside the training set compares two candidate classifiers using macro F1. The selected model is evaluated once on held-out sessions, and the script saves accuracy, per-class precision/recall/F1, confusion matrix and split metadata. After training, reload the model in the app and enable ML mode.

See [Day 2 setup](DAY2_SETUP.md) for collection instructions, validation and Git steps.

## Project layout

```text
posture_detector.py
train_model.py
posture_ai/
  engine.py
  features.py
  dataset.py
  ml.py
  vision.py
  ui.py
tests/
  test_engine.py
  test_ml.py
assets/
requirements.txt
```

## Privacy and limitations

Camera frames are processed locally and are not saved. Explicit training recording saves numeric features outside the Git checkout, by default in the user's .postureai folder. Do not publish private training data or load untrusted model artifacts.

The application is an experimental frontal-camera posture estimator, not a clinical tool or diagnosis. Model validation on held-out recording sessions does not establish generalization to new participants. The six features and thresholds depend on framing, camera angle and body proportions. The 43 automated tests exercise the pipeline, including synthetic inputs; real model metrics depend on the dataset you collect.

## Roadmap

1. Modular rule engine and calibration.
2. Labeled features, model training, grouped evaluation and ML inference.
3. SQLite session and event storage.
4. Analytics dashboard.
5. REST API and reports.
6. Performance benchmarks and packaging.
7. Portfolio and final release.

Author: Manan Patel
