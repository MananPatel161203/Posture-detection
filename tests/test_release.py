"""Release-mode checks, isolated demo data and portable ZIP contract."""
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

from build_windows import build_command, package_bundle
from posture_ai import __version__
from posture_ai.analytics import DateRange, load_dashboard
from posture_ai.dataset import data_dir
from posture_ai.demo import demo_home, seed_demo_history
from posture_ai.diagnostics import run_diagnostics
from posture_ai.reports import html_report
from posture_ai.storage import HistoryStore


class DemoTests(unittest.TestCase):
    def test_seeded_history_is_complete_and_balanced(self):
        with tempfile.TemporaryDirectory() as directory:
            today = date(2026, 12, 30)
            path = seed_demo_history(directory, today)
            store = HistoryStore(path)
            rows = store.recent_sessions()
            self.assertEqual(len(rows), 28)
            for row in rows:
                self.assertEqual(row["status"], "complete")
                self.assertEqual(row["stop_reason"], "synthetic demo")
                self.assertEqual(row["elapsed_ms"], sum(row[k] for k in (
                    "upright_ms", "slouch_ms", "unknown_ms", "excluded_ms")))
                self.assertEqual(row["alert_count"], 1)
            period = DateRange.parse("2026-12-24", "2026-12-30")
            self.assertEqual(load_dashboard(store, period).totals.session_count, 12)

    def test_seed_refuses_existing_db(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "posture_history_v1.sqlite3"
            path.write_bytes(b"do not overwrite")
            with self.assertRaises(FileExistsError):
                seed_demo_history(folder)
            self.assertEqual(path.read_bytes(), b"do not overwrite")

    def test_demo_home_preserves_original_user_home(self):
        with tempfile.TemporaryDirectory() as original:
            path = Path(original) / "sentinel.txt"
            path.write_text("unchanged", encoding="utf-8")
            with patch.dict(os.environ, {"POSTUREAI_HOME": original, "POSTUREAI_DEMO": "prior"}):
                with demo_home() as temporary:
                    self.assertNotEqual(temporary, Path(original))
                    self.assertEqual(data_dir(), temporary)
                    self.assertEqual(os.environ["POSTUREAI_DEMO"], "1")
                    self.assertTrue((temporary / "posture_history_v1.sqlite3").is_file())
                self.assertFalse(temporary.exists())
                self.assertEqual(data_dir(), Path(original))
                self.assertEqual(os.environ["POSTUREAI_DEMO"], "prior")
            self.assertEqual(path.read_text(encoding="utf-8"), "unchanged")
            self.assertEqual(list(Path(original).iterdir()), [path])

    def test_demo_env_restored_after_exception(self):
        with patch.dict(os.environ, {"POSTUREAI_HOME": "original", "POSTUREAI_DEMO": "0"}):
            with self.assertRaises(RuntimeError):
                with demo_home() as directory:
                    raise RuntimeError("simulated startup failure")
            self.assertEqual(os.environ["POSTUREAI_HOME"], "original")
            self.assertEqual(os.environ["POSTUREAI_DEMO"], "0")
            self.assertFalse(directory.exists())

    def test_demo_report_is_labeled(self):
        with demo_home() as directory:
            data = load_dashboard(HistoryStore(directory / "posture_history_v1.sqlite3"), DateRange.recent(7))
            self.assertIn("SYNTHETIC DEMO", html_report(data))


class DiagnosticsTests(unittest.TestCase):
    def test_headless_report_is_successful_and_no_camera(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "report.json"
            self.assertEqual(run_diagnostics(target), 0)
            report = json.loads(target.read_text(encoding="utf-8"))
            self.assertEqual(report["status"], "ok")
            self.assertEqual(report["version"], __version__)
            self.assertFalse(report["camera_used"])
            self.assertFalse(report["desktop_requested"])
            self.assertEqual(len(report["checks"]), 3)

    def test_desktop_diagnostic_failure_is_not_silenced(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "report.json"
            with patch("posture_ai.diagnostics.desktop_smoke", side_effect=RuntimeError("missing dependency")):
                with self.assertLogs("posture_ai.diagnostics", level="ERROR"):
                    self.assertEqual(run_diagnostics(target, desktop=True), 1)
            report = json.loads(target.read_text(encoding="utf-8"))
            self.assertEqual(report["status"], "failed")
            self.assertIn("missing dependency", report["error"])
            self.assertTrue(report["desktop_requested"])

    def test_desktop_diagnostic_success_contract(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "report.json"
            with patch("posture_ai.diagnostics.desktop_smoke", return_value=["mock desktop import"]):
                self.assertEqual(run_diagnostics(target, desktop=True), 0)
            self.assertIn("mock desktop import", json.loads(target.read_text(encoding="utf-8"))["checks"])

    def test_version_cli_does_not_import_gui(self):
        root = Path(__file__).resolve().parents[1]
        result = subprocess.run([sys.executable, str(root / "posture_detector.py"), "--version"],
                                capture_output=True, text=True, check=True)
        self.assertEqual(result.stdout.strip(), "2.0.0")


class PackagingTests(unittest.TestCase):
    def test_command_uses_current_interpreter_and_onedir(self):
        command = build_command(Path("project"), "python.exe")
        self.assertEqual(command[:3], ["python.exe", "-m", "PyInstaller"])
        for value in ("--onedir", "--windowed", "mediapipe", "customtkinter"):
            self.assertIn(value, command)

    def test_package_requires_internal_folder(self):
        with tempfile.TemporaryDirectory() as folder:
            app = Path(folder) / "app"
            app.mkdir()
            (app / "PostureAI.exe").write_bytes(b"fixture")
            with self.assertRaises(ValueError):
                package_bundle(app, Path(folder) / "release")

    def test_bundle_checksum_and_folder_structure(self):
        with tempfile.TemporaryDirectory() as folder:
            app = Path(folder) / "app"
            (app / "_internal").mkdir(parents=True)
            (app / "PostureAI.exe").write_bytes(b"fixture exe")
            (app / "_internal" / "runtime.dat").write_bytes(b"fixture runtime")
            (app / "README.md").write_text("fixture", encoding="utf-8")
            target, checksum = package_bundle(app, Path(folder) / "release")
            self.assertEqual(checksum.read_text().split()[0], hashlib.sha256(target.read_bytes()).hexdigest())
            with ZipFile(target) as archive:
                self.assertIsNone(archive.testzip())
                self.assertEqual(set(archive.namelist()), {"PostureAI/PostureAI.exe",
                                                           "PostureAI/_internal/runtime.dat", "PostureAI/README.md"})


if __name__ == "__main__":
    unittest.main()
