# AI Posture Monitor

A real-time posture monitoring desktop app built with Python, OpenCV, MediaPipe, and CustomTkinter. It analyzes webcam input, detects slouching, and gives live visual feedback plus a sound alert.

<!-- Add a screenshot: ![Demo](assets/demo.png) -->

## Features

- Real-time webcam posture monitoring
- Pose estimation with MediaPipe landmarks
- Slouch detection using a posture ratio (ear-to-shoulder height / shoulder width)
- Non-blocking sound alert with cooldown
- Modern dark UI with rounded buttons
- Live status and ratio overlay

## Tech Stack

Python, OpenCV, MediaPipe, NumPy, Pillow, CustomTkinter, Winsound

## How It Works

1. Capture frames from the webcam.
2. Extract ear and shoulder landmarks with MediaPipe Pose.
3. Compute the midpoint of both ears and both shoulders.
4. Posture ratio = (vertical ear-to-shoulder distance / shoulder width) x 100.
5. If the ratio drops below the threshold (default 35), show a warning and play a sound.

## Installation

Requires Windows (uses `winsound`) and Python 3.9-3.12.

```bash
git clone https://github.com/MananPatel161203/Posture-detection.git
cd Posture-detection
python -m pip install -r requirements.txt
python posture_detector.py
```

## Usage

Click **Start Camera**, sit in front of the webcam, and watch the status. Click **Stop Camera** to pause.
Tune the threshold in `posture_detector.py` (`posture_ratio < 35`) to fit your camera setup.

## Future Improvements

- Calibration mode
- Posture history and analytics
- CSV export of posture logs
- Standalone .exe packaging

## Author

Manan Patel

## License

MIT
