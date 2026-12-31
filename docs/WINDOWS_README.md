# PostureAI 2.0.0 — Windows desktop bundle

Extract the **whole** PostureAI folder to a writable location and open PostureAI.exe. Keep the _internal directory next to the EXE. No Python installation should be required for the frozen desktop bundle.

This is a portable, unsigned build, not an installer. Only launch a build from a trusted source; keep Windows protections enabled. If Windows or endpoint security blocks the unsigned package, use the source installation instead or ask your administrator.

- Choose Start camera to monitor posture; calibrate while comfortably upright.
- Stop the camera before closing or running external camera benchmarks.
- Analytics and History use local saved sessions.
- ML is optional; use the source checkout to train a trusted compatible model.
- Logs, preferences and history default to %USERPROFILE%\.postureai. Set POSTUREAI_HOME before launching if you want a different data location.
- To open isolated synthetic history for a demonstration, run from PowerShell: `Start-Process .\PostureAI.exe -ArgumentList '--demo' -Wait`. The demo folder is disposable and labeled synthetic.
- This bundle is the desktop application only. The FastAPI server, training CLI, independent report and benchmark commands are available from the source repository.

The build workflow performs frozen no-camera diagnostics, not interactive webcam or display validation. Verify the webcam and UI on your own Windows computer before distributing the binary.

Source, documentation and limitations: https://github.com/MananPatel161203/Posture-detection
