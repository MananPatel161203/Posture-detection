"""Launch PostureAI, or run isolated demo / release diagnostics."""
import argparse
import logging
import sys
from contextlib import contextmanager, redirect_stderr, redirect_stdout
from pathlib import Path

from posture_ai import __version__


@contextmanager
def launch_logging(path=None):
    # A PyInstaller windowed executable has no console streams. Provide a local
    # diagnostic log instead, while retaining normal console output for source use.
    if getattr(sys, "frozen", False) and (sys.stdout is None or sys.stderr is None):
        if path is None:
            from posture_ai.dataset import data_dir
            path = data_dir() / "desktop.log"
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as handle:
            with redirect_stdout(handle), redirect_stderr(handle):
                logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s", stream=handle, force=True)
                try:
                    yield
                finally:
                    logging.shutdown()
    else:
        logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
        yield


def launch_desktop():
    with launch_logging():
        try:
            from posture_ai.ui import PostureApp
            PostureApp().mainloop()
        except Exception:
            logging.exception("Could not start or run PostureAI")
            raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--version", action="store_true")
    modes.add_argument("--demo", action="store_true", help="Open disposable synthetic history.")
    modes.add_argument("--self-test-report", type=Path, help="Run no-camera desktop diagnostics and write JSON.")
    args = parser.parse_args()
    if args.version:
        print(__version__)
        return 0
    if args.self_test_report:
        with launch_logging(args.self_test_report.with_suffix(".log")):
            from posture_ai.diagnostics import run_diagnostics
            return run_diagnostics(args.self_test_report, desktop=True)
    if args.demo:
        from posture_ai.demo import demo_home
        with demo_home():
            launch_desktop()
        return 0
    launch_desktop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
