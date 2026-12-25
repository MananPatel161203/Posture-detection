# Changelog

## 2.0.0-dev.1 — Day 1 core upgrade (development)

- Separated posture geometry, calibration, temporal classification, alert gating, MediaPipe adapter and desktop UI.
- Corrected pixel-space measurements for actual frame dimensions.
- Added landmark confidence checks and unreliable-pose status.
- Added personal calibration, median smoothing, hysteresis and sustained-state detection.
- Released camera and model when stopped or closed; handled camera and processing errors.
- Added camera-independent unit tests and Windows manual acceptance checklist.
- Kept the previous main launch filename and real-time audio feedback.

This is a development build, not a released or clinically validated product. Preserve the existing repository's historical changelog when integrating.
