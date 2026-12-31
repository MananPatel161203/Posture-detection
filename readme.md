# PostureAI

[![PostureAI CI](https://github.com/MananPatel161203/Posture-detection/actions/workflows/postureai-ci.yml/badge.svg)](https://github.com/MananPatel161203/Posture-detection/actions/workflows/postureai-ci.yml)

A local-first desktop application for webcam posture monitoring, session history and analytics. Built with Python, OpenCV, MediaPipe, CustomTkinter, scikit-learn, SQLite, Matplotlib and FastAPI.

## Features

- Real-time pose estimation, personalized calibration, sustained-state detection and sound alerts.
- Optional supervised learning with manually labeled numeric features, Logistic Regression/Random Forest comparison and session-grouped evaluation.
- SQLite session history, SQL aggregation, interactive charts, date filters, light/dark themes, and HTML/CSV exports.
- Eight read-only REST endpoints with pagination, validation, local Swagger documentation and downloadable reports.
- Synthetic demo mode using disposable history, repeatable benchmarks, and cross-platform CI.

## Quick start

Windows x64 with Python 3.11 is recommended for the desktop application.

```powershell
python -m pip install -r requirements.txt
python posture_detector.py
```

Start the camera, calibrate while comfortably upright, and stop the camera to save a session. A trained ML model is not required.

To explore the dashboard without collecting personal session history:

```powershell
python posture_detector.py --demo
```

The demo is explicitly labeled synthetic and uses temporary data deleted when the application closes. Your original history is not modified.

## Local API

```powershell
python serve_api.py
```

Open http://127.0.0.1:8000/docs. The desktop works independently; the API is read-only and intentionally bound to loopback, without authentication. Do not expose it publicly.

| Endpoint (GET under /api/v1) | Purpose |
|---|---|
| /health | Database readiness |
| /sessions | Paginated session history |
| /sessions/{session_id} | Session summary |
| /sessions/{session_id}/intervals | Posture intervals |
| /sessions/{session_id}/alerts | Alert triggers |
| /analytics | Filtered analytics |
| /reports/summary.html | HTML report |
| /reports/summary.csv | CSV report |

Examples: [HTTP requests](examples/api_requests.http).

## Evaluation and benchmarks

```powershell
python train_model.py --summary
python evaluate_model.py --demo
python benchmark.py --samples 300
python generate_report.py --days 7
```

After collecting independent recording sessions with both labels, run `python evaluate_model.py` to evaluate fresh models without replacing your local deployed model. Run `python train_model.py` when ready to deploy a compatible model. Synthetic results are smoke tests, not accuracy on real people.

Close the desktop camera before explicitly measuring live pipeline performance:

```powershell
python benchmark.py --camera 0 --samples 120
```

Component timing is not webcam FPS. Live pipeline FPS excludes UI drawing, database writes and audio. See [Day 6 setup](DAY6_SETUP.md) for measurement details.

## Architecture

```mermaid
flowchart TD
    A[Webcam] --> B[MediaPipe pose landmarks]
    B --> C[Geometry and calibrated rule engine]
    B --> D[Manual numeric feature labels]
    D --> E[Local grouped ML training]
    E --> F[Optional confidence-gated classifier]
    C --> G[Hybrid decision and alerts]
    F --> G
    G --> H[Session tracking]
    H --> I[(Local SQLite)]
    I --> J[Desktop analytics and history]
    I --> K[Read-only FastAPI]
    I --> L[HTML and CSV reports]
```

See [Architecture](docs/ARCHITECTURE.md) and [SQL queries](sql/analytics.sql).

## Testing and release

```powershell
python -m pip install -r requirements-ci.txt
python -m unittest discover -s tests -v
python -m coverage run --branch --source=posture_ai -m unittest discover -s tests -v
python -m coverage report --show-missing
```

The Day 6 GitHub Actions run completed all four Windows/Linux Python 3.11/3.12 jobs. Its Windows local coverage report showed 59% overall branch-inclusive coverage (99% core engine and 96% API). The Day 7 suite passed 135 headless tests in development; rerun CI for the final commit. The desktop and webcam still require manual verification.

Version 2.0.0 is prepared for release. To create a portable Windows desktop bundle, run the manual **PostureAI Windows Build** GitHub workflow or build locally with the [release instructions](DAY7_SETUP.md). Release tagging and distribution are separate steps after verifying the actual binary.

## Privacy and limitations

Camera frames are processed locally and not recorded. Numeric training features, model, history, settings and exports stay in the user's .postureai folder by default; do not commit these files. Only load models you trained and trust. Posture classification depends on camera framing and data quality; it is not a medical assessment. Held-out recording sessions do not represent unseen people.

- [Release notes](RELEASE_NOTES.md)
- [Day 7 setup](DAY7_SETUP.md)
- [Demonstration and screenshot checklist](docs/DEMO_GUIDE.md)
- [Day 7 test report](DAY7_TEST_REPORT.md)

Author: Manan Patel
