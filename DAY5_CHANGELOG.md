# Day 5 — 2.0.0-dev.5

- Added versioned read-only FastAPI endpoints for health, session lists/details, intervals, alerts, analytics and report downloads.
- Added parameterized SQLite queries, bounded pagination, typed response schemas and error handling.
- Added a loopback-only Uvicorn launcher, host validation and no-cache responses.
- Added locally served Swagger UI assets when installed, with a dependency-free offline API explorer fallback.
- Added self-contained HTML and bucket CSV reports via the dashboard, CLI and API downloads.
- Added persistent sound toggle and selectable alert cooldown.
- Added REST request examples and 21 new automated tests (106 total).
- Retained Day 1–4 functionality and existing database schema.

No public deployment or recurring report scheduler is installed. Windows desktop and the installed Swagger browser UI require local verification.
