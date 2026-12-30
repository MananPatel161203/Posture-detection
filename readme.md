# PostureAI

Real-time webcam posture monitoring and interactive analytics with Python, OpenCV, MediaPipe, CustomTkinter, scikit-learn, SQLite and Matplotlib.

The application combines a modular posture detector, personalized calibration, optional supervised learning, transactional session history, and a local dashboard. A trained model is not required.

## Features

- Live webcam pose estimation, confidence checks, smoothing, calibration and alerts.
- Manually labeled feature collection and grouped logistic regression/random forest evaluation.
- SQLite sessions, posture intervals, alert events and SQL aggregation.
- Multi-page navigation: Live monitor, Analytics and History.
- Date presets, custom date filters, daily/weekly/monthly grouping, weighted KPIs and previous-period comparison.
- Interactive score/coverage trends and stacked posture duration charts with hover and click-to-pin.
- Dark/light themes, session tables and CSV exports.

## Start

Use Windows Python 3.11 (recommended; same interpreter as earlier versions):

```powershell
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python posture_detector.py
```

Start the camera to record a session. Stop to finalize it, then refresh Analytics or browse History. The dashboard shows completed sessions only and never substitutes sample data for your history. All prior sessions remain in the existing SQLite database.

See [Day 4 setup](DAY4_SETUP.md) for a manual verification checklist and Git instructions.

## Architecture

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
    I --> J[Date filtering and weighted KPI rollups]
    J --> K[Interactive dashboard]
    I --> L[History and CSV exports]
```

## Analytics and data model

| Table | Key | Purpose |
|---|---|---|
| sessions | session_id | Start/end, local start date, completion status and elapsed time |
| posture_intervals | session_id + start_ms | Contiguous posture intervals and detector source |
| alert_events | session_id + offset_ms | Alert trigger offsets and sources |

The tracker checkpoints in transactions roughly every five seconds and accounts conservatively for unknown gaps. Calibration and labeled training capture are excluded from scoring.

Score = upright time / classified time × 100. Coverage = classified time / non-excluded time × 100. Ratios are recalculated from summed durations (not averaged per session). Unavailable scores are NULL, and daily aggregates include completed sessions only. Calendar buckets use the session's local start date.

```powershell
python history.py --summary
python analytics_report.py --days 7 --group day
python analytics_report.py --days 30 --group week
python history.py --export
```

Read-only SQL examples: [history queries](sql/analytics.sql) and [dashboard queries](sql/dashboard_queries.sql).

## Optional model training

Collect at least five separate camera sessions, ideally 30 upright and 30 slouch samples each. Then:

```powershell
python train_model.py --summary
python train_model.py
```

The pipeline compares Logistic Regression and Random Forest using grouped cross-validation and reserves complete sessions for evaluation. Reload the chosen model in the Live monitor and enable Use trained model. Rule-based inference remains available if the model is missing or uncertain. See [Day 2 setup](DAY2_SETUP.md).

## Privacy and limitations

Video is processed locally without recording frames. Numeric features, models, session history, preference and exports are stored in the user's .postureai folder by default, outside the checkout. Do not commit private user data or load untrusted serialized models.

The detector estimates frontal-camera posture, not clinical conditions or health. Score describes time classified by the detector rather than objective posture quality. Model evaluation on held-out sessions does not prove generalization to other people. The 85 automated tests exercise data, model, database and chart behavior; the Windows desktop integration still requires local verification.

## Roadmap

1. Modular engine and calibration.
2. Feature collection, model training and inference.
3. Database, session history and exports.
4. Interactive analytics dashboard.
5. REST API and reporting.
6. Benchmarks, integration testing and packaging.
7. Portfolio and final release.

Author: Manan Patel
