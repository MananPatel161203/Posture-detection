# Day 4 — Interactive analytics dashboard

## 1. Update the existing checkout

Close PostureAI first. In VS Code, from the existing repository:

```powershell
cd "C:\JOBS\Posture-detection"
git status
```

If the working tree is clean, run `git pull --ff-only origin main`. If there is an error, stop and resolve it without force pushing.

Extract the ZIP contents directly into the repository root. Replace matching files after backing up any custom changes. Keep .git, .github, .gitignore, assets, LICENSE, push.py, changelog.md and all previous setup and test reports. The lowercase readme.md name is intentional. Do not create an extra Day 4 subfolder.

Day 4 adds Matplotlib for embedded, interactive desktop charts. Keep the same interpreter used for Day 3.

```powershell
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python posture_detector.py
```

Expected result: 85 tests pass. You do not need a trained ML model. SQLite history from Day 3 is reused unchanged.

## 2. Navigation

Use the top navigation to switch between Live monitor, Analytics and History. The camera stays active if you navigate away from the live page. A camera indicator and Stop camera button are visible on every page. Stop the camera when you finish monitoring.

- Live monitor: all earlier controls and metrics, optional ML and feature collection.
- Analytics: completed-session KPIs, prior-period comparison, charts and period breakdown.
- History: individual session records, daily summaries and CSV export.
- Dark/Light: switch the application theme; preference is saved locally.

## 3. Generate real history first

If you have no saved sessions, start and stop the camera for a few normal sessions. Open History and confirm they appear. Visit Analytics. Empty periods correctly show no available scores instead of fictional data. Only completed sessions contribute to the dashboard.

1. Choose 7, 30 or 90 days. The range is inclusive of today.
2. Choose Day, Week or Month grouping (calendar weeks start Monday).
3. For a custom filter, enter dates in YYYY-MM-DD and click Apply.
4. Hover over a chart bucket to see actual values. Click to pin a bucket; click it again to unpin.
5. Use Refresh after finishing another session.
6. Switch both themes and check the charts and session table remain readable.

The maximum selectable range is 3,660 days, with at most 366 displayed buckets. Group longer ranges by Week or Month. Partial first/last calendar buckets include only dates inside the selected range.

KPI comparisons use an immediately preceding range of equal calendar length. Score uses total upright/classified time, not a simple average of session scores. Coverage uses classified/non-excluded time. Missing scores are not drawn as zero; dates without sessions are visibly absent from score trends. Session date follows the existing local start-date convention, including sessions crossing midnight.

## 4. Optional command-line verification

These commands read the same database and do not open the camera:

```powershell
python history.py --summary
python analytics_report.py --days 7 --group day
python analytics_report.py --days 30 --group week
```

For a specific date range:

```powershell
python analytics_report.py --start 2026-12-01 --end 2026-12-31 --group month
```

The JSON report includes totals, prior-period values and each bucket. All durations ending in _ms are milliseconds. Do not interpret the detector score as a medical diagnosis.

## 5. Data privacy

The original database, model and numeric training data remain in `%USERPROFILE%\.postureai\`. Day 4 adds `ui_settings.json` there. The theme can be changed without affecting history. Existing database schema and CSV export behavior have not changed. The dashboard does not call a server, upload data, or introduce sample records.

## 6. Manual checklist and Git

- [ ] 85 tests pass locally.
- [ ] Start/stop camera, rule detection, calibration, and history still work.
- [ ] Analytics opens and handles an empty range.
- [ ] Create a real session, then refresh Analytics; KPIs and charts update.
- [ ] Date filters, grouping, hover and click-to-pin work.
- [ ] Dark and light themes are readable; preference survives relaunch.
- [ ] History page and four CSV exports still work.
- [ ] Camera stop works from Analytics/History.
- [ ] Private data and generated cache files are outside Git.

Review the changed files first. Make sure existing .gitignore excludes __pycache__/ and *.py[cod]. Then stage intended files only:

```powershell
git status
git add posture_ai tests sql analytics_report.py requirements.txt readme.md DAY4_SETUP.md DAY4_CHANGELOG.md DAY4_TEST_REPORT.md
git diff --cached --stat
git commit -m "Day 4: Add interactive analytics dashboard and themes"
git push origin main
git status
```

If any command reports an error, stop and share its output. No force push needed.
