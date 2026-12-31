# PostureAI

[![PostureAI CI](https://github.com/MananPatel161203/Posture-detection/actions/workflows/postureai-ci.yml/badge.svg)](https://github.com/MananPatel161203/Posture-detection/actions/workflows/postureai-ci.yml)

Real-time webcam posture monitoring and local analytics with Python, OpenCV, MediaPipe, CustomTkinter, scikit-learn, SQLite, Matplotlib and FastAPI.

The modular application combines a customizable rule-based posture detector, optional supervised learning, transactional session history, interactive analytics and a read-only REST service. No trained ML model is required.

## Features

- Live pose estimation, confidence checks, smoothing and personalized calibration.
- Configurable sound alerts and cooldown, persisted preferences.
- Manually labeled features, Logistic Regression/Random Forest comparison, session-grouped evaluation and optional inference.
- SQLite interval tracking, transactional checkpoints, SQL aggregation and CSV snapshots.
- Live Monitor, Analytics and History pages; date filters, interactive charts, light/dark modes.
- Typed REST endpoints, pagination, API docs and report downloads.
- Self-contained HTML and CSV report generation through the desktop dashboard, command line or API.
- Held-out model evaluation, confusion matrix, baseline comparison, confidence coverage and reproducible component / webcam pipeline benchmarks.
- GitHub Actions headless tests on Windows and Linux, Python 3.11 and 3.12, static correctness checks and coverage artifacts.

## Start

Use Windows Python 3.11 (recommended):

```powershell
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python posture_detector.py
```

Start and stop the camera to create completed sessions. The dashboard and reports use actual saved history. The API is optional.

## Local REST API

```powershell
python serve_api.py
```

Documentation: http://127.0.0.1:8000/docs  
OpenAPI schema: http://127.0.0.1:8000/openapi.json

| GET endpoint under /api/v1 | Purpose |
|---|---|
| /health | Database readiness |
| /sessions | Date/status filters, pagination |
| /sessions/{session_id} | One session |
| /sessions/{session_id}/intervals | Posture intervals |
| /sessions/{session_id}/alerts | Alert triggers |
| /analytics | Weighted KPIs, period comparison and buckets |
| /reports/summary.html | Self-contained HTML |
| /reports/summary.csv | Numeric bucket report |

Use `python serve_api.py --port 8001` if needed. The service is bound to loopback and has no authentication; do not expose it on a public network. Swagger uses local static assets when installed; an offline explorer is provided as fallback.

## Reporting

```powershell
python generate_report.py --days 7 --group day
python generate_report.py --days 30 --group week
python analytics_report.py --days 7 --group day
python history.py --summary
python history.py --export
```

The HTML report includes charts, weighted KPIs, comparison and period breakdown. The CSV retains exact durations and bucket metrics. Reports and history are saved privately outside the Git checkout.

## Architecture

```mermaid
flowchart TD
    A[Webcam] --> B[MediaPipe pose features]
    B --> C[Rule engine and optional ML]
    B --> D[Manual labels and local feature data]
    D --> E[Model training and grouped evaluation]
    E --> C
    C --> F[Desktop monitor and alert gate]
    C --> G[Session tracker]
    F --> G
    G --> H[(SQLite history)]
    H --> I[SQL session and daily views]
    I --> J[Date-filtered analytics]
    J --> K[Interactive dashboard]
    J --> L[FastAPI read-only service]
    J --> M[HTML and CSV report generator]
    I --> N[History and CSV export]
```

## Database and analytics

| Table | Key | Purpose |
|---|---|---|
| sessions | session_id | Start/end, local date, completion status, duration |
| posture_intervals | session_id + start_ms | Posture intervals and detector source |
| alert_events | session_id + offset_ms | Alert trigger offsets |

Views aggregate session and daily history. Checkpoints are transactional. Calibration and deliberate training capture are excluded from score and coverage; missing pose is unknown. Score is upright / classified time, coverage is classified / non-excluded time. Missing scores are null. Daily groups use local start date and completed sessions only. See [SQL examples](sql/analytics.sql) and [dashboard SQL](sql/dashboard_queries.sql).

## Optional ML training

Collect at least five separate sessions with ideally 30 upright and 30 slouch examples each.

```powershell
python train_model.py --summary
python train_model.py
```

The pipeline selects a classifier via grouped cross-validation and evaluates it with held-out recording sessions. Reload the trained model in Live Monitor; missing or uncertain models fall back to the rule detector. See [Day 2 setup](DAY2_SETUP.md).

## Evaluation and benchmarks

Start with a clearly labeled synthetic example (no dataset or trained model needed):

```powershell
python evaluate_model.py --demo
python benchmark.py --samples 300 --warmup 20
```

Once actual labeled sessions are collected, run `python evaluate_model.py`. This retrains the grouped evaluation pipeline in temporary storage, compares the selected model with training-majority and uncalibrated single-frame ratio baselines on the same held-out sessions, then writes aggregate HTML, JSON and confusion-matrix CSV. It never replaces the local deployed model. Synthetic scores are not human posture accuracy.

To measure actual pipeline FPS, first stop the desktop camera, then explicitly run `python benchmark.py --camera 0 --samples 120`. Add `--ml` to include the trusted locally trained model. Camera measurements include capture, pose processing and detector computation; they exclude GUI rendering, database and audio. Component timings are operations/sec, not webcam FPS. Reports remain local and contain no camera images.

## Automated quality checks

```powershell
python -m pip install -r requirements-ci.txt
python -m ruff check --select E9,F63,F7,F82 posture_ai tests
python -m coverage run --branch --source=posture_ai -m unittest discover -s tests -v
python -m coverage report --show-missing
python -m coverage html
```

The [CI workflow](.github/workflows/postureai-ci.yml) runs on main pushes, pull requests and manual dispatch. All four Windows/Linux Python 3.11/3.12 combinations run the headless test suite, static correctness checks and synthetic smoke tests. Coverage XML and HTML are retained as workflow artifacts. Desktop UI and real webcam are not exercised by CI, and coverage includes those untested modules. The badge shows the workflow's actual result after GitHub runs it.

## Documentation and privacy

- [Day 6 setup](DAY6_SETUP.md) and [test report](DAY6_TEST_REPORT.md).
- [Day 5 setup](DAY5_SETUP.md) and [API request examples](examples/api_requests.http).
- [Day 4 setup](DAY4_SETUP.md), [Day 3 setup](DAY3_SETUP.md).
- Automated verification: `python -m unittest discover -s tests -v` (123 tests in the development environment).

Camera frames are processed locally and not recorded. Numeric training features, model, history, preferences and exports are stored in the user's .postureai directory by default. Do not publish personal data or load untrusted model artifacts. The API is an unauthenticated local service, not a public deployment.

Posture is a frontal-camera estimate, not a medical condition or clinically validated measurement. Held-out sessions are not unseen participants. Real-world model performance depends on collected data. Windows desktop and Swagger browser integration require local verification.

## Roadmap

1. Modular detection and calibration.
2. Feature collection, training and inference.
3. Database and history.
4. Analytics dashboard.
5. Local REST API and reporting.
6. Model evaluation, benchmarks and cross-platform CI.
7. Portfolio and final release.

Author: Manan Patel
