# Day 2 — 2.0.0-dev.2

- Added six scale-relative landmark features with a versioned schema.
- Added explicitly labeled numeric data collection and distinct camera-session IDs.
- Added local CSV validation, rate limiting and per-label collection limits.
- Added training-session GroupKFold model comparison and grouped holdout evaluation.
- Added locally trained logistic regression/random forest model selection and artifact persistence.
- Added optional live ML inference with confidence gating and temporal filtering.
- Retained Day 1 rule-based detector, camera lifecycle, calibration, and audio controls.
- Added 18 automated tests for the new pipeline (43 total).
- Added private local data location and clear evaluation limitations.

This development build has not been validated using real webcam data in the development environment. Append this entry to the existing lowercase changelog.md if desired.
