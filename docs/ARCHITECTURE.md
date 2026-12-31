# PostureAI architecture

## Core pipeline

The desktop app follows a layered design. MediaPipe Pose estimates landmarks on frames obtained via OpenCV. The geometry layer validates visibility, shoulder span and frontal framing, then computes scale-normalized features. The temporal rule engine applies calibration-derived thresholds, hysteresis, smoothing, delay and unknown states rather than treating every frame as a final classification.

With a compatible model and explicit ML enablement, the hybrid detector uses high-confidence classifier outputs through the same sustained-state filter; missing or uncertain predictions fall back to the rule engine. The session tracker stores elapsed-time segments rather than frame counts, excludes calibration and training intervals, and records alert triggers. UI rendering does not define the data model.

```mermaid
flowchart LR
    A[Camera] --> V[Vision adapter]
    V --> F[Validated feature vector]
    F --> R[Rule state machine]
    F --> M[Optional classifier]
    R --> H[Hybrid decision]
    M --> H
    H --> U[Desktop status and alerts]
    H --> S[Session tracker]
    S --> DB[(SQLite)]
    DB --> D[Dashboard and history]
    DB --> API[FastAPI]
    DB --> RE[Report generator]
```

## Modules and boundaries

| Module | Responsibility |
|---|---|
| vision.py | Native camera-frame to landmarks/geometry adapter |
| engine.py, features.py | Testable geometry, calibration, temporal logic and feature validation |
| dataset.py, ml.py | Local manual labels, grouped training, model loading and confidence fallback |
| session.py, storage.py | Monotonic duration accounting, transactional SQLite checkpoints, views |
| analytics.py, charts.py, reports.py | Date-range aggregates, charts and report rendering |
| ui.py, dashboard_ui.py, history_ui.py | Desktop navigation and camera lifecycle |
| api.py, api_models.py, api_queries.py | Read-only API contracts, validation, pagination and local docs |
| evaluation.py, benchmarking.py | Independent offline evaluation and measured latency/throughput |
| demo.py, diagnostics.py | Isolated synthetic history and no-camera release checks |

## Storage and data semantics

```mermaid
erDiagram
    SESSIONS ||--o{ POSTURE_INTERVALS : contains
    SESSIONS ||--o{ ALERT_EVENTS : contains
    SESSIONS {
        string session_id PK
        string started_at_utc
        string start_local_date
        string ended_at_utc
        string status
        int elapsed_ms
    }
    POSTURE_INTERVALS {
        string session_id PK,FK
        int start_ms PK
        int end_ms
        string posture
        string source
    }
    ALERT_EVENTS {
        string session_id PK,FK
        int offset_ms PK
        string source
    }
```

The SQLite schema stores completed and open sessions. Foreign keys, composite keys and validation protect interval consistency. Summary views aggregate durations, classification coverage, alert triggers and slouch episodes. Analytics and reports use completed sessions only, assigned by local start date. Score is upright time divided by classified time; zero denominator yields null. It is not a health score.

## Engineering decisions

- **Local-first:** no cloud camera upload or stored frames; the API reads only local history and is not publicly deployed.
- **Session grouping:** training/testing splits whole recording sessions to avoid leakage from adjacent frames. The holdout is not an independent-participant study.
- **Frame-time logic:** real elapsed time drives delayed states and analytics; stale or missing poses become unknown.
- **Cross-platform verification:** headless CI covers logic, database and API on four configurations. Actual camera, Tk desktop interactions and packaged execution are separate release checks.
- **Demo:** separate temporary data home with 28 synthetic completed sessions; no modifications to existing session history.
- **Release:** portable one-directory Windows binary with adjacent runtime files. Source remains the route for training, API and benchmark CLIs.

No model performance on real users, clinical benefit, production multi-user security, or full-app FPS is claimed without measurements.
