# Day 1 verification report

## Automated checks

- Runtime: Python 3.12.16, Linux.
- Dependency-free unit tests: 25 passed, 0 failures, 0 errors.
- Syntax compilation: all application and test modules passed.
- Reproduce: `python -m unittest discover -s tests -v`
- Compile: `python -m compileall -q posture_detector.py posture_ai tests`

Test coverage by behavior (not code-coverage percentages):
- Geometry: actual pixel dimensions, resolution invariance, visibility, invalid inputs, narrow/tilted shoulders.
- Calibration: stable baseline, minimum duration and samples, unstable baseline, interrupted or stale samples.
- State engine: sustained change, median smoothing, hysteresis, recovery, invalid measurements and frame gaps.
- Alert gate: cooldown and mute state.

## Not verified

The execution environment lacks MediaPipe, OpenCV, CustomTkinter and a Windows webcam. The graphical runtime, dependency installation, sound playback, camera lifecycle with real hardware, detection accuracy on real people, and performance have not been tested. The engine tests use synthetic inputs and do not establish real-world ML accuracy. Complete the Windows manual checklist in DAY1_SETUP.md before merging.

The existing remote GitHub repository was not altered or verified.
