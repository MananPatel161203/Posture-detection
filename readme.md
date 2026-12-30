# PostureAI

Real-time webcam posture monitoring and analytics with Python, OpenCV, MediaPipe, CustomTkinter, scikit-learn and SQLite.

The desktop application combines a reusable rule-based posture engine, personal calibration, optional supervised learning, and persistent session analytics. No trained model is required to monitor posture or save session history.

## Features

- Webcam pose estimation, confidence checks and personalized calibration.
- Smoothed posture classification, sound alerts and optional trained model.
- Manually labeled landmark-feature collection, logistic regression/random forest comparison and grouped model evaluation.
- Persistent SQLite sessions, posture intervals and alert events.
- Live posture score and classification coverage, historical session and daily summaries.
- Transactional checkpoints, SQL analytics and four CSV exports.

## Start

Use the same Windows Python 3.11 interpreter as the earlier version:

```powershell
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python posture_detector.py
```

Start the camera; a history session begins automatically. Stop camera to finalize it. Open History to inspect previous sessions or export a CSV snapshot.

## System architecture

```mermaid
flowchart TD
    A[Webcam] --> B[MediaPipe pose features]
    B --> C[Rule engine and optional ML]
    B --> D[Manual labels and local feature data]
    D --> E[Model training and grouped evaluation]
    E --> C
    C --> F[Live monitor and alert gate]
    C --> G[Session tracker]
    F --> G
    G --> H[(SQLite history)]
    H --> I[SQL session and daily views]
    I --> J[History window and CSV exports]
```

## SQLite schema

| Table | Key | Purpose |
|---|---|---|
| sessions | session_id | Start/end, local start date, completion status, elapsed time |
| posture_intervals | session_id + start_ms | Contiguous classified, unknown or excluded intervals and detector source |
| alert_events | session_id + offset_ms | Alert trigger offsets and sources |

The tables use foreign keys, constraints, indexed session dates, and transactional batches. Views session_summary and daily_summary calculate duration-weighted scores, coverage, and episodes. The tracker uses monotonic time, coalesces adjacent intervals, checkpoints roughly every five seconds, and excludes calibration and labeled-data collection from scoring. All times with the _ms suffix use milliseconds.

Score = upright / classified time × 100. Coverage = classified / non-excluded time × 100. Unknown intervals are not classified. Scores are NULL where classification is absent; daily totals exclude open/incomplete sessions.

## History commands

```powershell
python history.py
python history.py --summary
python history.py --export
```

See [Day 3 setup](DAY3_SETUP.md) and [SQL examples](sql/analytics.sql).

## Optional model training

Collect upright and slouch examples in at least five distinct camera sessions; aim for 30 valid samples per label per session.

```powershell
python train_model.py --summary
python train_model.py
```

The six geometric features are validated and manually labeled. Whole sessions are held out. The pipeline compares logistic regression and random forest via grouped training cross-validation, then evaluates the selected model on held-out recording sessions. After training, reload the model and enable ML in the app. If no model is available or predictions are uncertain, rule-based detection remains usable.

See [Day 2 setup](DAY2_SETUP.md) for details.

## Project structure

```text
posture_detector.py
train_model.py
history.py
posture_ai/
  engine.py
  features.py
  dataset.py
  ml.py
  vision.py
  storage.py
  session.py
  history_ui.py
  ui.py
tests/
  test_engine.py
  test_ml.py
  test_history.py
sql/analytics.sql
assets/
requirements.txt
```

## Privacy and limitations

Camera frames are processed locally without recording video. Numeric training features, locally trained models, SQLite history and exports are saved outside the checkout by default in the user's .postureai folder. Do not publish your private data or load untrusted serialized models.

The detector estimates frontal-camera posture, not medical conditions or spine curvature. The score describes time classified by the detector, not objective clinical posture quality. Model evaluation on held-out sessions is not validation on unseen participants. All 65 automated tests pass in the development environment; Windows camera and UI integration should be tested locally before release.

## Roadmap

1. Modular engine and calibration.
2. Feature collection, model training and inference.
3. Database, session history and export.
4. Interactive analytics dashboard.
5. REST API and reports.
6. Benchmarking, integration tests and packaging.
7. Portfolio and final release.

Author: Manan Patel
