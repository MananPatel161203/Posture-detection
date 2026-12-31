# Day 7 — Final release and presentation

## 1. Update the existing PostureAI repository

Close camera apps and API server. Check Git status and back up custom changes. If clean, use `git pull --ff-only origin main` (stop if it fails). Extract the Day 7 ZIP contents directly into C:\JOBS\Posture-detection. Merge directories, replace matching files and keep the existing .git, .github, .gitignore, LICENSE, assets, push.py, changelog and Day 1–6 docs. The archive uses lowercase readme.md intentionally. Day 5 fixes and the Day 6 workflow are retained.

```powershell
python -m pip install -r requirements.txt
python -m pip install -r requirements-ci.txt
python -m unittest discover -s tests -v
python posture_detector.py --version
```

Expected 135 tests and version 2.0.0. Test normal desktop startup with `python posture_detector.py`, start/stop a camera session, check History/Analytics and optional alerts. Check the API with `python serve_api.py` and http://127.0.0.1:8000/docs. The source app still works without a trained local model.

## 2. Capture a real demonstration

```powershell
python posture_detector.py --demo
```

A fresh temporary data home contains 28 clearly synthetic completed sessions from the preceding 14 days. The desktop has a visible synthetic banner. Switch to Analytics/History and capture screenshots; stop any camera before exiting. The demo uses no original history or preferences; it is deleted when the process finishes normally. Don't publish synthetic scores as real accuracy. See docs/DEMO_GUIDE.md for the capture list and 75-second recording outline. Screenshot files are not fabricated or included.

## 3. Push and check normal CI

Add build/coverage outputs to the existing .gitignore if missing (keep its existing rules):

```gitignore
build/
dist/
release/
.venv-build/
*.spec
.coverage
.coverage.*
htmlcov/
coverage.xml
.ruff_cache/
__pycache__/
*.pyc
```

Review the change list; do not stage personal data. Stage the intended files only:

```powershell
git status
git add .github/workflows/postureai-ci.yml .github/workflows/postureai-windows-build.yml posture_ai/__init__.py posture_ai/demo.py posture_ai/diagnostics.py posture_ai/ui.py posture_ai/reports.py posture_detector.py build_windows.py requirements-build.txt tests/test_release.py readme.md docs career RELEASE_NOTES.md DAY7_SETUP.md DAY7_CHANGELOG.md DAY7_TEST_REPORT.md
git add .gitignore
git diff --cached --stat
git commit -m "Day 7: Prepare PostureAI 2.0.0 release and portfolio materials"
git push origin main
git status
```

If you didn't change .gitignore its add is harmless. Run commands individually; stop on errors and never force push. The PostureAI CI workflow should run again on the four test configurations. Wait for success before tagging.

## 4. Build the Windows desktop bundle

Recommended: use GitHub Actions so your existing desktop dependencies are not disturbed.

1. Repository → Actions → PostureAI Windows Build.
2. Choose Run workflow and main, then wait for the run. This is a separate manual build, not a deployment.
3. If it succeeds, download artifact postureai-windows-x64. Extract that artifact ZIP, then extract PostureAI-2.0.0-windows-x64.zip. Keep the whole PostureAI folder containing PostureAI.exe and _internal. The artifact includes SHA-256 and desktop-smoke.json. If it fails, inspect logs and the failure diagnostics artifact.
4. Verify the SHA-256 with `Get-FileHash .\PostureAI-2.0.0-windows-x64.zip -Algorithm SHA256` and compare with the accompanying .sha256 text file. Integrity is not a signing or authenticity guarantee.
5. Launch PostureAI.exe, verify the desktop UI, camera start/stop, calibration, saved completed history, analytics and export; optionally launch demo using `Start-Process .\PostureAI.exe -ArgumentList '--demo' -Wait` from the extracted app folder.

The build runs PyInstaller with onedir and windowed options, includes CustomTkinter and MediaPipe assets, then executes the frozen binary's --self-test-report mode (blank-frame MediaPipe inference, GUI imports, SQLite and HTML report checks; no real webcam opened). It adds README, project LICENSE if present, installed-build-environment dependency inventory and available license/notice files; review redistribution suitability before publishing. The unsigned bundle contains only the desktop app and adjacent runtime files, not the separate CLI/API (available via source). No Python installation should be needed to run a successfully tested frozen bundle; exact Windows compatibility is not assumed. If security software blocks it, use the source installation or consult your administrator. Do not bypass protections.

Local alternative, in a fresh Windows x64 Python 3.11 virtual environment:
```powershell
py -3.11 -m venv .venv-build
.\.venv-build\Scripts\python.exe -m pip install -r requirements-build.txt
.\.venv-build\Scripts\python.exe build_windows.py
```

If the Python Launcher is unavailable, use the installed 64-bit Python 3.11 interpreter to create the environment. The expected output is release/PostureAI-2.0.0-windows-x64.zip and matching .sha256 after the frozen diagnostic passes. The extracted application log defaults to the local .postureai data home; report errors rather than publishing an unverified package. Build outputs are not committed.

## 5. Create a release only after verification

Confirm the final CI and the desktop binary checks passed; inspect git status and current branch. Verify the tag `v2.0.0` does not already exist (`git tag -l v2.0.0` and `git ls-remote --tags origin refs/tags/v2.0.0`). If there is no existing tag and main has the intended commit:

```powershell
git tag -a v2.0.0 -m "PostureAI 2.0.0"
git push origin v2.0.0
```

GitHub → Releases → Draft a new release → choose tag v2.0.0 → title PostureAI 2.0.0 → paste RELEASE_NOTES.md (update prepared/pending language only where verified). Attach the checked Windows ZIP and checksum if appropriate. Review the release and publish manually. Do not replace existing tags or upload an untested/blocked executable. GitHub creates source archives for the tag; the manual build workflow itself does not publish any release.

## 6. Career and portfolio

Open career/CAREER_MATERIALS.md for resume bullets, LinkedIn description and announcement, and interview talking points. Career metrics reference the verified Day 6 CI and coverage; update 123 to 135 cross-platform only after the new matrix succeeds. Use actual labeled sessions and benchmark measurements for real performance claims.

Copy career/postureai-project.html into the root of your separate portfolio repo and add the two links from the career guide to an existing-style project card. The page returns to index.html. Preview before committing and pushing that separate repository. We haven't modified or published your portfolio.

## Final release checklist

- [ ] All 135 tests pass locally; new CI 4/4 succeeds.
- [ ] Normal desktop and real local webcam work; history and reports preserved.
- [ ] Demo has clear synthetic banner; existing history unchanged.
- [ ] Swagger documentation, health and reports work.
- [ ] Windows build workflow succeeds, frozen diagnostic passes, checksum verified.
- [ ] Extracted bundle validated on your own Windows device; review notices and security.
- [ ] Real screenshots captured and reviewed; no private data pushed.
- [ ] Tag and release created manually when ready.
- [ ] Portfolio and LinkedIn updated separately with honest verified metrics.
