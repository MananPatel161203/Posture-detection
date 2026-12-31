# Day 5 — FastAPI, reports and alert settings

## 1. Update the project

Close the desktop app and any local api server. In the existing Windows checkout:

```powershell
cd "C:\JOBS\Posture-detection"
git status
```

If clean, run `git pull --ff-only origin main`. Stop if it fails; never force push. Back up any custom code. Extract the ZIP **contents directly into the root** (no outer Day 5 folder). Keep .git, .github, .gitignore, assets, LICENSE, push.py, changelog.md and previous Day 1–4 docs. The lowercase readme.md filename is deliberate to prevent capitalization conflicts.

Install the new dependencies and test with your existing Python interpreter:

```powershell
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
```

Expected: 106 passing tests. No trained ML model is required. Prior SQLite history is reused with no schema migration.

## 2. Run the desktop app

```powershell
python posture_detector.py
```

Create a few completed camera sessions if you have none. The Analytics page now offers **Save report**. Stop the camera, choose your intended filters, click Refresh, then Save report. This saves the latest displayed analytics snapshot as HTML and CSV. Open the displayed folder to view the files.

The live control panel has a Sound alerts switch and cooldown choices of 2, 5, 10, 15, 30 or 60 seconds. Changes are applied immediately and saved on this device, and should survive relaunch. Detection thresholds and Day 1 calibration behavior are unchanged. Alert counts refer to detector sound-alert triggers, not verified sound playback.

## 3. Start the local API

Use a separate VS Code terminal, while the desktop application is open or closed:

```powershell
python serve_api.py
```

Open this address in your browser:

```text
http://127.0.0.1:8000/docs
```

The default service binds only to IPv4 loopback (127.0.0.1). Swagger UI is served from local installed assets with no CDN. If those assets are unavailable, /docs offers an offline API explorer and /openapi.json instead. You can also call endpoints directly in a browser.

If port 8000 is busy:

```powershell
python serve_api.py --port 8001
```

Use the corresponding URL. Stop the server with Ctrl+C. The desktop app works independently; the server is optional.

### REST endpoints

| Method | Path | Output |
|---|---|---|
| GET | /api/v1/health | Service and database readiness |
| GET | /api/v1/sessions | Paginated session summaries |
| GET | /api/v1/sessions/{session_id} | Individual summary |
| GET | /api/v1/sessions/{session_id}/intervals | Paginated posture intervals |
| GET | /api/v1/sessions/{session_id}/alerts | Paginated alert triggers |
| GET | /api/v1/analytics | Weighted current/previous-period KPIs and buckets |
| GET | /api/v1/reports/summary.html | Download standalone HTML report |
| GET | /api/v1/reports/summary.csv | Download bucket CSV report |

Useful URLs:
- http://127.0.0.1:8000/api/v1/health
- http://127.0.0.1:8000/api/v1/sessions?days=30&status=complete&limit=20&offset=0
- http://127.0.0.1:8000/api/v1/analytics?days=7&group=day
- http://127.0.0.1:8000/api/v1/analytics?start=2026-12-01&end=2026-12-31&group=month
- http://127.0.0.1:8000/api/v1/reports/summary.html?days=7&group=day

Swagger exposes these parameters and response schemas. Alternatively choose an example in the offline explorer and send a request. The API uses parameterized SQLite queries and bounded pagination. Invalid dates/parameters return 422, unknown valid-format session IDs return 404, and unavailable history returns 503. POST and other write methods are unsupported.

Sessions can include open/incomplete rows; dashboard analytics and reports use completed sessions only. Dates are inclusive local session-start dates. Durations ending in _ms are milliseconds. The preceding comparison range is the same number of calendar days. Scores are null when no valid classified time exists.

## 4. Automated report command

Generate a report on demand without opening the GUI or starting the API:

```powershell
python generate_report.py --days 7 --group day
python generate_report.py --days 30 --group week
python generate_report.py --start 2026-12-01 --end 2026-12-31 --group month
```

Open report.html in your browser. It has embedded charts, KPIs, prior-period comparison, breakdown and a bucket table. The report is self-contained and printable, including using the browser's Print to PDF option. report.csv contains exact duration and metric columns. The report generator is scriptable for future scheduling; it does not install a recurring task itself.

## 5. Privacy and service boundaries

The home directory remains `%USERPROFILE%\.postureai\` by default (override via POSTUREAI_HOME outside the checkout). Day 5 adds:
- alert_settings.json
- reports/postureai-report-.../report.html and report.csv

All reporting uses real saved history. The API returns private local session IDs and derived posture records but never images or training files. The local API has no authentication and is intended for trusted local use only. Do not expose it via a public host, reverse proxy, network tunnel, or port forwarding. Host-header checks reject unrelated hostnames; responses disable caching; no cross-origin access is configured. Local processes can still access the service. Stop the server when done.

## 6. Manual checklist

- [ ] 106 unit/integration tests pass.
- [ ] Existing live monitor, analytics and history still work.
- [ ] Change cooldown / sound, relaunch and confirm preference.
- [ ] Generate a report from Analytics and open HTML/CSV.
- [ ] Start server and open /docs and /api/v1/health.
- [ ] Execute sessions / analytics endpoints and compare with history.
- [ ] Download HTML and CSV reports using the API.
- [ ] Stop server with Ctrl+C and confirm the desktop app still works.
- [ ] Check that personal data, reports, models and caches are excluded from Git.

## 7. Push to GitHub

After verification, review `git status`. Make sure .gitignore excludes Python caches and do not stage local personal data.

```powershell
git add posture_ai tests examples serve_api.py generate_report.py requirements.txt readme.md DAY5_SETUP.md DAY5_CHANGELOG.md DAY5_TEST_REPORT.md
git diff --cached --stat
git commit -m "Day 5: Add FastAPI backend and automated reports"
git push origin main
git status
```

Run commands individually; stop on an error. Send the test output and API health/docs screenshot before Day 6.
