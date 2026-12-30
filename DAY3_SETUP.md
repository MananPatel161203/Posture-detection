# Day 3 setup — SQLite session history

## 1. Update the repository

Close the app. Back up custom changes and verify the existing checkout:

```powershell
cd "C:\JOBS\Posture-detection"
git status
```

If the working tree is clean, run `git pull --ff-only origin main`. If it fails, stop and resolve the divergence safely. Do not force push.

Extract the ZIP **contents** directly into this repository root. Replace matching application files, preserving .git, .github, .gitignore, assets, LICENSE, push.py, changelog.md and prior setup/test reports. The lowercase readme.md name is intentional to avoid Windows capitalization conflicts. Do not create a separate Day 3 folder or overwrite your training data.

No new third-party packages are needed: SQLite is built into Python. Keep the same interpreter from Day 2. Install requirements only if needed.

```powershell
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python posture_detector.py
```

Expected: 65 passing tests. No trained ML model or labeled dataset is required for Day 3.

## 2. Create your first history session

1. Leave the "Use trained model" switch off if you have not trained a model.
2. Start camera. History recording starts automatically after successful camera initialization.
3. Optionally calibrate while facing the camera. Calibration time is excluded.
4. Sit comfortably and allow the live detector to classify normal posture. The five metrics below the camera update as the session progresses. A dash means there is no valid score yet.
5. For a short functional check, try a comfortable posture change and return upright. Leave the frame briefly to see unknown time affect coverage rather than posture score.
6. Stop camera. The footer should say "History: session saved." Repeat to record a second session.
7. Open History at the top right. Select Sessions or Daily summary, and use Refresh. The session table contains saved checkpoints including incomplete sessions. Daily summary uses completed sessions only.
8. Close and reopen the application. History should still show the earlier sessions.

## 3. Inspect and export history without opening the camera

```powershell
python history.py
python history.py --summary
python history.py --export
```

The first command lists recent sessions; the second shows weighted daily summaries; the third exports four CSV files to a new folder. You can also export from the History window.

Default local location: `%USERPROFILE%\.postureai\`

- `posture_history_v1.sqlite3`: SQLite database (private).
- `exports\postureai-...\sessions.csv`: session metrics.
- `daily_summary.csv`: daily completed-session aggregates.
- `posture_intervals.csv`: coalesced posture-state intervals in milliseconds.
- `alert_events.csv`: alert triggers, as session-relative millisecond offsets.

The same POSTUREAI_HOME environment variable used by Day 2 overrides this folder. Keep it outside your Git checkout. Existing Day 2 features, data and trained model are unaffected.

## 4. Understand the numbers

- Session time includes everything from camera start to stop.
- Upright and slouch times include only classified observations.
- Unknown time includes missing or checking pose and long frame gaps. Missing data is not assumed to be good posture.
- Calibration and intentional labeled training capture are excluded from score and coverage.
- Posture score = 100 × upright time / (upright + slouch time). A score is unavailable if nothing was classified (not 0%).
- Coverage = 100 × classified time / (session duration minus excluded time). Low coverage means a score may be based on little evidence.
- Alerts count detector alert triggers when sound is enabled, not successful audio playback.
- Slouch episodes count contiguous slouch intervals, even across database checkpoints or detector-source changes.
- Daily summaries are weighted by total classified duration. Each session belongs to its local start date, including sessions crossing midnight.

The score is an experimental monitoring metric, not a medical assessment. History records the detector's output, not independently verified ground truth.

Sessions checkpoint around every five seconds. A normal stop or clean window close saves the final interval. If the app crashes or the database becomes unavailable, previously committed checkpoints remain visible as open/incomplete. They do not contribute to daily completed-session averages. Database errors are logged and live detection continues; the footer indicates when history is not saved. A gap longer than 750 ms is conservatively accounted as unknown.

## 5. Automated and manual verification

- [ ] 65 automated unit tests pass.
- [ ] Existing camera, calibration, rule-based and optional ML controls work.
- [ ] Session timer and metrics update.
- [ ] Stop camera saves the session.
- [ ] Another camera session creates another row.
- [ ] Reopening the app retains history.
- [ ] History daily summary includes completed sessions.
- [ ] Four CSVs export and open.
- [ ] Database and exports stay outside the Git repository.

Read-only SQL examples are in sql/analytics.sql. For a database viewer or interview demonstration, use your local database; do not publish private session records.

## 6. Git update

Review git status before staging. Ensure .gitignore excludes __pycache__/ and *.py[cod], and do not add personal data, model files, SQLite files, WAL/SHM sidecars or exported CSVs.

```powershell
git status
git add posture_ai tests sql history.py readme.md DAY3_SETUP.md DAY3_CHANGELOG.md DAY3_TEST_REPORT.md
git diff --cached --stat
git commit -m "Day 3: Add SQLite session tracking and analytics"
git push origin main
git status
```

These commands assume the previously pushed Day 2 files are unchanged apart from the intended Day 3 upgrade. If you modified any other project files, review them separately before staging.

Send the unit test result, History screenshot, and terminal output from history.py --summary before moving to Day 4.
