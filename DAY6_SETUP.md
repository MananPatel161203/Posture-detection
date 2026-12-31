# Day 6 — Model evaluation, benchmarking and CI

## Update

Close the camera app and local server. In the existing checkout, check Git status and back up any custom work. If clean, run `git pull --ff-only origin main`. Stop if it fails. Extract the ZIP contents directly into the existing repository, including the hidden-named .github folder. Merge the folders and replace matching files; do not delete existing workflows, .git, .gitignore, assets, LICENSE, push.py, changelog or the previous-day documents. This bundle includes both Day 5 fixes.

```powershell
cd "C:\JOBS\Posture-detection"
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
```

Expected: 123 tests, OK. No webcam or labeled data needed for the automated tests. Desktop dependencies must be installed only for desktop/camera features. Headless CI dependencies are installed separately below.

## ML evaluation

Start without your own dataset:

```powershell
python evaluate_model.py --demo
```

Open evaluation.html in the printed folder. The synthetic features intentionally overlap and use fixed seed 42. Results are synthetic smoke-test results only; never advertise these numbers as accuracy on people.

For actual local measurements, use the Day 2 Live Monitor manual-label controls. Start/stop the camera between independent recordings; record both labels in each session. The minimum is 5 separate complete recording sessions containing 20 valid examples per label; ideally collect 30 per label in more than five sessions under varied recording conditions. Collect more sessions rather than artificially duplicating rows. Use comfortable natural poses; stop if uncomfortable. See DAY2_SETUP.md.

```powershell
python train_model.py --summary
python evaluate_model.py
```

The evaluator trains fresh candidates in temporary storage, holding out entire recording sessions via grouped split. Only training sessions are used in cross-validation/model selection. Test-session metrics include accuracy, per-class precision/recall/F1/support, macro F1 and a confusion matrix. The report compares selected-model predictions with a training-majority baseline and the default single-frame ratio cutoff on exactly the same held-out examples. Neither baseline measures the calibrated temporal hybrid detector. Confidence coverage uses probability <= 0.30 or >= 0.70; macro F1 for covered examples is reported separately and is not full hybrid accuracy.

The evaluation does not overwrite a deployed model, alter the dataset or save session identifiers in its reports. The generated metrics depend on the supplied data, and do not establish generalization to unseen participants. Repeatedly tuning on the same holdout may bias estimates; collect additional independent recordings for final testing.

To deploy a model for the desktop app when ready, use the original `python train_model.py` command and reload it in Live Monitor.

## Performance benchmarking

No camera needed:

```powershell
python benchmark.py --samples 300 --warmup 20
```

This reports geometry/features/rule state-update latency (mean, median, p95, min, max) and operations per second. These synthetic component results exclude MediaPipe and are not webcam FPS. To include trusted locally trained classifier probability latency, add `--ml`.

Close all camera apps first. Sit comfortably in front of the camera, then explicitly opt in:

```powershell
python benchmark.py --camera 0 --samples 120 --warmup 20
```

The camera is opened only for this command. The benchmark does not open a preview window or save camera images. It captures warmup and measured frames, measures read + pose processing + detector latency, pose processing latency separately, effective pipeline FPS, frame dimensions and valid-pose proportion, and releases the camera. If camera 0 is unavailable try --camera 1. Use Ctrl+C to stop early. Results exclude GUI rendering, session database and sound; observed FPS is not the complete application FPS. Benchmark numbers vary by hardware, camera, lighting and software; do not claim results from someone else's machine. The optional --ml switch requires a compatible model you trained locally.

## Local report locations

Default storage remains %USERPROFILE%\.postureai (POSTUREAI_HOME can override it):
- evaluation/demo-... or recorded-.../evaluation.html, metrics.json, confusion_matrix.csv
- benchmarks/benchmark-.../benchmark.json

No actual model, personal feature dataset, images, history DB or benchmark result is included in the ZIP. Keep generated user data private.

## Quality checks and GitHub Actions

```powershell
python -m pip install -r requirements-ci.txt
python -m ruff check --select E9,F63,F7,F82 posture_ai tests
python -m coverage run --branch --source=posture_ai -m unittest discover -s tests -v
python -m coverage report --show-missing
python -m coverage html
```

Open htmlcov/index.html for local HTML coverage. Coverage includes desktop modules that headless tests do not exercise. There is no fabricated coverage percentage or arbitrary coverage gate. Do not commit generated .coverage, htmlcov/, coverage.xml, caches or personal data. Add these patterns to your existing .gitignore if missing (keep all old rules):
```gitignore
.coverage
.coverage.*
htmlcov/
coverage.xml
.ruff_cache/
__pycache__/
*.pyc
```

The workflow .github/workflows/postureai-ci.yml runs on main pushes, PRs and manual dispatch. It tests Python 3.11 and 3.12 on Ubuntu and Windows. Matrix jobs install headless requirements, perform selected Ruff correctness checks, compile modules, run branch coverage tests, generate coverage reports, and run demo evaluation and component benchmark smoke tests. Coverage artifacts are retained for 14 days. No live camera or private data is needed. This is continuous integration, not public deployment.

## Publish Day 6

After testing, review Git status. Stage the intended code and documentation only (include .gitignore if you edited it). Do not force push.

```powershell
git status
git add .github/workflows/postureai-ci.yml posture_ai/__init__.py posture_ai/ml.py posture_ai/evaluation.py posture_ai/benchmarking.py tests/test_quality.py evaluate_model.py benchmark.py requirements-ci.txt readme.md DAY6_SETUP.md DAY6_CHANGELOG.md DAY6_TEST_REPORT.md
git diff --cached --stat
git commit -m "Day 6: Add model evaluation, benchmarks and cross-platform CI"
git push origin main
git status
```

Open GitHub → Actions → PostureAI CI. Wait for all four jobs, inspect failed logs if any. Download coverage artifacts from a successful workflow run. Existing workflows may also run. The README badge updates based on actual CI status. The workflow has not been executed on GitHub during development.

## Manual checks

- [ ] 123 tests pass locally.
- [ ] Swagger docs and /api/v1/health still work.
- [ ] Demo HTML and JSON explicitly say synthetic.
- [ ] Component results do not claim webcam FPS.
- [ ] Optional webcam pipeline test produces a measured FPS and valid-pose rate.
- [ ] Real labeled dataset evaluated when available; synthetic metrics never represented as human accuracy.
- [ ] GitHub Actions succeeds on the four jobs and coverage artifacts are present.
