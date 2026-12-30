# Day 3 verification

## Automated checks

- 65 tests passed: all 25 Day 1 tests, 18 Day 2 tests and 22 new Day 3 tests.
- Actual temporary SQLite databases tested schema/versioning, foreign keys, transaction rollback, checkpoint persistence, interval continuity, source provenance, exclusions, missing frames, weighted daily aggregation, session score/coverage, and CSV exports.
- Python compilation passed.
- CLI history listing, daily summary and CSV export checked using temporary simulated sessions.
- Environment: Linux, Python 3.12.16, SQLite 3.55.0, scikit-learn 1.8.0, NumPy 2.3.5, joblib 1.5.3.

Reproduce:
```powershell
python -m unittest discover -s tests -v
python -m compileall -q posture_ai history.py train_model.py posture_detector.py tests
```

## Limitations

Windows webcam, CustomTkinter history window, sound and actual user session behavior could not be tested here because OpenCV, MediaPipe and CustomTkinter are not installed in this development environment. The ML regression tests use temporary synthetic numeric fixtures and the installed Linux dependencies, not the exact Windows dependency set. No real user records or accuracy metrics are included. Verify the live app using DAY3_SETUP.md.

The stored score is a rule/ML classification summary, not clinically validated. The SQLite data remains private by default and the remote repository was not modified.
