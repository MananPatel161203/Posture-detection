# Day 3 — 2.0.0-dev.3

- Added a versioned SQLite database with session, posture interval and alert event tables.
- Added foreign keys, indexes, constraints, transactional checkpoints and SQL summary views.
- Added monotonic duration tracking, conservative gap handling, and calibration/training exclusions.
- Added live session duration, upright/slouch duration, posture score and classification coverage.
- Added session and daily history window plus command-line history and CSV export.
- Added four consistent CSV snapshots and read-only SQL analytics examples.
- Retained Day 1 detection and Day 2 data collection, optional ML training and inference.
- Added 22 automated history tests (65 total).

Append this entry to the existing changelog.md if desired. Live Windows camera and history UI verification remain pending.
