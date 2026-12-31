# Demonstration and screenshots

Capture the actual running program rather than mockups. Don't expose your face, personal history, filesystem paths or account information unless you intentionally choose to.

## Recommended screenshots

Create a folder assets/screenshots in the existing repository if desired.

| Filename | Capture |
|---|---|
| monitor.png | Desktop Live Monitor, camera stopped or a voluntarily captured neutral pose |
| analytics.png | Demo Analytics page, select a 7-day period and keep the synthetic banner visible |
| history.png | Demo History page showing synthetic completed sessions |
| api.png | Local Swagger UI, expand the health endpoint and execute it |
| evaluation.png | HTML evaluation demo with synthetic label visible |
| ci.png | A successful GitHub Actions summary with all four jobs |

To prepare dashboard data:
```powershell
python posture_detector.py --demo
```
The isolated database contains 28 invented sessions spanning the preceding 14 days. It is removed when the app closes. Demo report HTML is also identified as synthetic. Do not publish the temporary demo CSV as measured data.

Use Win+Shift+S to capture only the needed window. Save the files with the names above. If adding images to readme.md, use relative Markdown links only after the files actually exist. Commit only screenshots you reviewed. If any image includes a person, make sure you have permission to publish it.

## 75-second demo outline

- 0–12 s: Open the live monitor and explain the local-only pipeline.
- 12–25 s: Show calibration and controls; explain smoothing, confidence and sound alerts.
- 25–45 s: Open the synthetic demo analytics/history and show session summaries with the synthetic banner.
- 45–58 s: Open local Swagger and execute health; show analytics/report endpoints.
- 58–68 s: Open the synthetic evaluation report and explain grouped held-out sessions; do not claim demo accuracy as real performance.
- 68–75 s: Show four successful CI jobs, then the GitHub repository.

Use your own narration and actual screen recording. The screenshot checklist is included, but images and recordings are not generated or claimed to exist.
