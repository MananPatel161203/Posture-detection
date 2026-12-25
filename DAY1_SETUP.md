# Root directory upgrade

This ZIP contains the same Day 1 application code and tests, without the outer project folder. Copy all its contents directly into your existing Posture-detection repository.

Before copying:
1. Back up your existing files and resolve the rejected Git push. Check git status in the repository root. If clean, run git pull --rebase origin main. If local changes are present or conflicts occur, resolve them before replacing files.
2. Review the existing README before replacing it. Keep the existing .git directory, .github directory, assets, LICENSE, push.py, .gitignore and changelog.
3. Copy the ZIP contents to the repository root. Only after verifying that the new root application works, remove the duplicate PostureAI_Day1 subfolder if it is part of the repo and contains no unique work.
4. Review DAY1_CHANGELOG.md and append its entry to your existing changelog if desired.

Check that your existing .gitignore includes __pycache__/, *.py[cod], .venv/, .env, and any private logs. Do not commit generated caches or private files.

From the root, run:

```powershell
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python posture_detector.py
```

The application code is unchanged from the Day 1 build; 25 engine tests passed. Run the live app on Windows and check camera start/stop, calibration, detection and sound. Once confirmed, check git status, stage only intended changes, commit, and push. If Git reports a conflict or non-fast-forward rejection, stop and resolve it rather than force pushing.
