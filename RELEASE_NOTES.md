# PostureAI v2.0.0 — Release notes (prepared)

## Highlights

- Modular webcam posture estimation and personalized calibration.
- Optional session-grouped supervised learning with rule fallback.
- SQLite duration-based history, interactive analytics, local themes, adjustable alert settings, HTML and CSV export.
- Read-only FastAPI service with 8 endpoints, local Swagger UI (including OpenAPI 3.0 compatibility), validation and report downloads.
- Offline model evaluation, baseline comparisons, confusion matrix, component benchmarks and explicitly opt-in camera-pipeline FPS.
- Four-way Windows/Linux CI matrix; coverage artifacts.
- Synthetic-history demo isolated from existing data.
- Portable Windows build script, manual build workflow, frozen no-camera diagnostics, checksums.

## Compatibility and release gates

Existing history DB and feature/model schema remain unchanged. Rule-based desktop detection works without a trained model. Python 3.11 x64 Windows is the target for portable builds. No executable has been verified or published by the preparation process. First run the Day 7 tests and CI, then the manual Windows build, download and verify the artifact, and test desktop/camera behavior on Windows. Create the GitHub Release only after the checks pass.

Before distributing a binary, review its dependency licensing/notices and provenance. The generated EXE is unsigned; do not bypass operating-system security controls. The source repository remains the alternative installation path.

No real-world accuracy, medical validation or public deployment is asserted.
