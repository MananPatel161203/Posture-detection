# Day 1 | Setup and repository update

## 1. Check it in a separate folder first

Extract the ZIP into a new folder. Do not overwrite your existing Git project until the new version works on your Windows machine.

Open that extracted folder in VS Code and run:

```powershell
python --version
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python posture_detector.py
```

Use the same interpreter for all commands; if needed substitute `py -3.11` for `python` throughout. The automated suite has 25 tests and requires no webcam.

## 2. Manual acceptance checklist

- [ ] Launch app without Python errors.
- [ ] Before pressing Start, camera is not active.
- [ ] Start camera; preview and live ratio are displayed.
- [ ] Stand outside the frame; ratio clears and unreliable pose is reported.
- [ ] Return to the frame; sit upright and calibrate for five seconds.
- [ ] Frontal posture changes held for more than one second can trigger an alert.
- [ ] Brief changes do not immediately trigger an alert.
- [ ] Return upright; status recovers after sustained evidence.
- [ ] Mute sound; new sound alerts stop.
- [ ] Toggle landmarks; preview remains visible.
- [ ] Stop camera; check its indicator turns off.
- [ ] Start again, then close the window; camera releases.
- [ ] Press Reset calibration and confirm defaults return.

Camera angle and personal posture can affect classification. If an actual slouch does not trigger, share the live ratio while upright and while slouching so we can tune thresholds; do not treat the ratio as a medical measurement.

## 3. Integrate into existing GitHub repository

Repository: https://github.com/MananPatel161203/Posture-detection

Open your existing repository folder (the one that contains the hidden .git directory). The old chat mentions two folders, so do not assume which is the active one. Check:

```powershell
git status
git remote -v
git branch --show-current
```

Make sure origin points to your posture repository, the working tree is clean, and no merge or rebase is in progress. If any conflict is reported, stop and resolve it before copying files. If you are using main and the tree is clean:

```powershell
git pull --ff-only origin main
git switch -c day-1-core-upgrade
```

If the pull fails, do not force push or reset; share the error message. The branch command assumes the branch does not yet exist and main is checked out.

Copy the extracted folder's *contents* into the repository root, not the folder itself. Keep your existing .git, LICENSE, push.py (if desired), screenshots and unrelated work. Review README, CHANGELOG and .gitignore differences before replacing or merging. Do not overwrite your existing historical changelog; append the new entry. If prompted for existing files, review the changes first. Avoid copying __pycache__ or private logs.

Run the tests again in the repository directory, then:

```powershell
git status
git diff
git add posture_detector.py posture_ai tests requirements.txt README.md DAY1_SETUP.md CHANGELOG.md TEST_REPORT.md .gitignore
git diff --cached --stat
git commit -m "Refactor posture engine and add personal calibration"
git push -u origin day-1-core-upgrade
```

Open GitHub and create a pull request into main. Review changes and merge only after the Windows checklist passes. This avoids rewriting existing remote history. If you prefer to keep a prior README or changelog, do so and stage the reviewed edits instead.

## 4. Before Day 2

Share:
- The test result (terminal).
- A real screenshot of good posture and one of slouch detected.
- Whether Start, Stop and calibration work.
- The GitHub branch or pull request link, if pushed.

Do not add webcam photos containing other people without their permission.
