# PostureAI — Career materials for Manan Patel

Repository: https://github.com/MananPatel161203/Posture-detection

## Resume (ATS-friendly, use 2–3 bullets)

**PostureAI | AI-Powered Posture Monitoring and Analytics**  
Python, OpenCV, MediaPipe, scikit-learn, SQLite, FastAPI, GitHub Actions

- Developed a local-first computer vision application using OpenCV and MediaPipe, combining calibrated temporal posture detection with optional Logistic Regression and Random Forest classifiers evaluated on held-out recording sessions.
- Designed transactional SQLite session tracking, interactive Matplotlib dashboards, eight validated FastAPI endpoints, and automated HTML/CSV reports for duration-based posture analytics.
- Implemented cross-platform GitHub Actions CI with 123 automated tests verified across four Windows/Linux and Python 3.11/3.12 configurations; measured 99% branch-inclusive coverage of the core detection engine in the Day 6 local report.

Day 6 numbers above are verified. Day 7 adds 12 tests (135 locally). Update the CI bullet to 135 only once the final four-job workflow passes. Include measured pipeline FPS or real model accuracy only after generating valid results on your own data/hardware. No synthetic accuracy claims.

## LinkedIn project description

I built PostureAI, a desktop application that uses webcam-based pose estimation to monitor posture and analyze session history locally. It combines calibrated rule-based detection with optional supervised machine learning, SQLite storage, interactive analytics, and a FastAPI backend with Swagger documentation. I also implemented model evaluation, performance benchmarking, and a cross-platform GitHub Actions test pipeline.

**Technologies:** Python, OpenCV, MediaPipe, scikit-learn, FastAPI, SQLite, Matplotlib, CustomTkinter, GitHub Actions

**Project link:** https://github.com/MananPatel161203/Posture-detection

## LinkedIn announcement

I recently completed the development of PostureAI, a computer vision project focused on real-time posture monitoring and local analytics.

I started with webcam-based detection and gradually expanded the project to include personalized calibration, optional machine learning, SQLite session tracking, interactive dashboards, and a FastAPI backend.

One of the most valuable parts was building the testing pipeline. The Day 6 workflow successfully ran 123 automated tests across Windows and Linux using Python 3.11 and 3.12. I also added session-based model evaluation and a benchmarking tool to better understand the system's performance.

The project helped me strengthen my experience across AI, backend development, databases, and software testing. All webcam processing stays local.

GitHub: https://github.com/MananPatel161203/Posture-detection

#ComputerVision #Python #MachineLearning #FastAPI #SoftwareEngineering

## Portfolio integration

Copy postureai-project.html from this folder into the root of your existing portfolio repository alongside index.html. In your existing project listing (where FlowSync appears), add a new project card following its existing CSS classes and structure. Use the following details:

- **Title:** PostureAI
- **Description:** Local-first computer vision application for real-time posture monitoring, supervised learning, session history and interactive analytics. Includes eight REST endpoints, model evaluation, benchmarking and cross-platform CI.
- **Stack:** Python · OpenCV · MediaPipe · FastAPI · SQLite · scikit-learn · GitHub Actions
- **Details link:** postureai-project.html
- **Source link:** https://github.com/MananPatel161203/Posture-detection

Example link to place in your existing project card:
```html
<a href="postureai-project.html">View project</a>
<a href="https://github.com/MananPatel161203/Posture-detection">GitHub</a>
```

Review the page locally before pushing the portfolio repository, separately from the PostureAI repository. The page links back to index.html. No changes have been made to the existing portfolio repository.

## Interview talking points

1. Normalized landmarks to reduce sensitivity to display resolution and rejected unreliable visibility/framing.
2. Used hysteresis, smoothing and elapsed-time delays to reduce unstable frame-by-frame classifications.
3. Grouped train/test splits by recording session; selected candidates using training-group cross-validation.
4. Preserved rule fallback for uncertain ML outputs and separated synthetic tests from real-world evaluation.
5. Modeled session intervals and SQL summaries with transactional writes and duration-weighted scores.
6. Resolved Swagger version compatibility and Windows SQLite temporary-file cleanup without suppressing tests.
7. Built a four-configuration CI matrix with artifacts; explain the lower overall coverage because UI/native camera paths are not exercised headlessly.
