"""No-camera release smoke checks. Desktop dependencies only when explicitly tested."""
import json
import logging
from pathlib import Path
from tempfile import TemporaryDirectory

from . import __version__
from .engine import Point, measure
from .features import extract_features
from .storage import HistoryStore

LOG = logging.getLogger(__name__)


def headless_smoke():
    points = (Point(.4, .25), Point(.6, .25), Point(.3, .45), Point(.7, .45))
    if measure(*points, 640, 480) is None or extract_features(points, (-.1, -.1, 0., 0.), 640, 480) is None:
        raise RuntimeError("Geometry smoke test failed.")
    with TemporaryDirectory(prefix="postureai-smoke-") as directory:
        store = HistoryStore(Path(directory) / "fixture.sqlite3")
        if store.recent_sessions():
            raise RuntimeError("Expected an empty isolated database.")
        from .analytics import DateRange, load_dashboard
        from .reports import html_report
        data = load_dashboard(store, DateRange.recent(7))
        if "No completed sessions" not in html_report(data):
            raise RuntimeError("Report smoke test failed.")
    return ["geometry/features", "isolated SQLite", "Matplotlib HTML report"]


def desktop_smoke():
    # Import the same UI dependencies used by normal startup. Do not open Tk or a camera.
    import numpy as np
    from .ui import PostureApp
    from .vision import PoseTracker
    if not callable(PostureApp):
        raise RuntimeError("Desktop UI import failed.")
    tracker = PoseTracker()
    try:
        frame = np.zeros((120, 160, 3), dtype=np.uint8)
        image, _, _ = tracker.process(frame, show_landmarks=False)
        if image.shape != frame.shape:
            raise RuntimeError("Pose pipeline returned an unexpected image.")
    finally:
        tracker.close()
    return ["CustomTkinter UI import", "OpenCV + MediaPipe blank-frame inference"]


def run_diagnostics(path, *, desktop=False):
    """Create an explicit success/error report, never silently pass a failed check."""
    result = {"version": __version__, "status": "failed", "checks": [], "camera_used": False,
              "desktop_requested": desktop}
    try:
        result["checks"].extend(headless_smoke())
        if desktop:
            result["checks"].extend(desktop_smoke())
        result["status"] = "ok"
    except Exception as exc:
        LOG.exception("Release diagnostics failed")
        result["error"] = f"{type(exc).__name__}: {exc}"
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(result, indent=2), encoding="utf-8")
    return 0 if result["status"] == "ok" else 1
