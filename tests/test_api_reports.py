"""API contracts, local reporting and notification preferences."""
import base64
import csv
import io
import json
import re
import tempfile
import unittest
from datetime import date, datetime, timezone
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from posture_ai.alert_settings import (AlertPreferences, load_alert_preferences,
                                       save_alert_preferences, settings_path)
from posture_ai.analytics import DateRange, load_dashboard
from posture_ai.api import create_app
from posture_ai.engine import AlertGate, State
from posture_ai.reports import csv_report, dashboard_payload, html_report, write_report_files
from posture_ai.session import SessionTracker
from posture_ai.storage import HistoryStore

PERIOD = "start=2026-12-24&end=2026-12-30"
API = "/api/v1"


class APITests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.store = HistoryStore(self.root / "history.db")
        self.client = TestClient(create_app(self.store.path, swagger_assets=self.root / "missing"),
                                 base_url="http://127.0.0.1")
        self.client.__enter__()

    def tearDown(self):
        self.client.__exit__(None,None,None)
        self.temp.cleanup()

    def session(self, day, *, complete=True):
        t = SessionTracker(self.store, 0,
            wall_time=datetime.fromisoformat(day + "T12:00:00").replace(tzinfo=timezone.utc))
        t.observe(0, State.GOOD, "Rule-based")
        t.observe(.5, State.SLOUCH, "Rule-based", alert=True)
        if complete:
            t.finish(1, "stopped")
        else:
            t.observe(1, State.SLOUCH, "Rule-based")
            t.flush()
        return t.session_id

    def get(self, path):
        return self.client.get(API + path)

    def test_health_and_private_headers(self):
        response = self.get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["database"], "ready")
        self.assertEqual(response.headers["cache-control"], "no-store")
        self.assertEqual(response.headers["x-content-type-options"], "nosniff")
        self.assertNotIn(str(self.root), response.text)

    def test_host_restriction(self):
        response = self.client.get(API + "/health", headers={"Host": "not-local.example"})
        self.assertEqual(response.status_code, 400)

    def test_openapi_contract_and_offline_explorer(self):
        api_schema = self.client.get("/openapi.json").json()
        self.assertIn(API + "/analytics", api_schema["paths"])
        self.assertIn("SessionPage", api_schema["components"]["schemas"])
        r = self.client.get("/docs")
        self.assertEqual(r.status_code, 200)
        self.assertIn("offline API explorer", r.text)
        self.assertNotIn("https://", r.text)
        self.assertIn(r"+'\n'+", r.text)

    def test_local_swagger_static_assets_route(self):
        assets = self.root / "swagger"
        assets.mkdir()
        (assets/"swagger-ui-bundle.js").write_text("// fixture")
        (assets/"swagger-ui.css").write_text("/* fixture */")
        with TestClient(create_app(self.store.path, swagger_assets=assets),
                        base_url="http://localhost") as c:
            page = c.get("/docs")
            self.assertIn("/_docs/swagger-ui-bundle.js", page.text)
            self.assertIn("/_docs/swagger-ui.css", page.text)
            self.assertIn("/openapi-3.0.json", page.text)
            self.assertNotIn("cdn.jsdelivr.net", page.text)
            self.assertEqual(c.get("/_docs/swagger-ui.css").status_code, 200)

    def test_swagger_compatibility_preserves_canonical_schema(self):
        canonical = self.client.get("/openapi.json").json()
        legacy_response = self.client.get("/openapi-3.0.json")
        self.assertEqual(legacy_response.status_code, 200)
        legacy = legacy_response.json()
        self.assertEqual(legacy["openapi"], "3.0.3")
        self.assertEqual(set(legacy["paths"]), set(canonical["paths"]))
        schemas = legacy["components"]["schemas"]
        score = schemas["TotalsResponse"]["properties"]["score_pct"]
        self.assertEqual(score["type"], "number")
        self.assertTrue(score["nullable"])
        self.assertNotIn("anyOf", score)
        status = schemas["HealthResponse"]["properties"]["status"]
        self.assertEqual(status["enum"], ["ok"])
        self.assertNotIn("const", status)
        self.assertEqual(self.client.get("/openapi.json").json(), canonical)
        self.assertIn("offline API explorer", self.client.get("/explorer").text)
        self.assertEqual(self.get("/health").status_code, 200)

    def test_empty_sessions(self):
        result = self.get("/sessions?" + PERIOD).json()
        self.assertEqual(result["total"], 0)
        self.assertEqual(result["items"], [])

    def test_session_date_filter_pagination_and_status(self):
        self.session("2026-12-23")
        earlier = self.session("2026-12-25")
        later = self.session("2026-12-29")
        active = self.session("2026-12-30", complete=False)
        first = self.get("/sessions?" + PERIOD + "&limit=1").json()
        self.assertEqual(first["total"], 3)
        self.assertEqual(first["items"][0]["session_id"], active)
        second = self.get("/sessions?" + PERIOD + "&limit=1&offset=1").json()
        self.assertEqual(second["items"][0]["session_id"], later)
        done = self.get("/sessions?" + PERIOD + "&status=complete").json()
        self.assertEqual([r["session_id"] for r in done["items"]], [later, earlier])

    def test_session_detail_and_children(self):
        sid = self.session("2026-12-30")
        detail = self.get(f"/sessions/{sid}").json()
        self.assertEqual(detail["score_pct"], 50)
        self.assertEqual(detail["alert_count"], 1)
        intervals = self.get(f"/sessions/{sid}/intervals?limit=1&offset=1").json()
        self.assertEqual(intervals["total"], 2)
        self.assertEqual(intervals["items"][0]["posture"], "slouch")
        self.assertEqual(intervals["items"][0]["start_ms"], 500)
        alerts = self.get(f"/sessions/{sid}/alerts").json()
        self.assertEqual(alerts["total"], 1)
        self.assertEqual(alerts["items"][0]["offset_ms"], 500)

    def test_nonexistent_and_malformed_session_ids(self):
        for suffix in ("", "/intervals", "/alerts"):
            self.assertEqual(self.get("/sessions/" + "a"*32 + suffix).status_code, 404)
        self.assertEqual(self.get("/sessions/invalid").status_code, 422)

    def test_validation(self):
        for path in ("/sessions?limit=0", "/sessions?offset=-1", "/sessions?limit=201",
                     "/sessions?status=invalid", "/analytics?days=0", "/analytics?group=year",
                     "/analytics?start=2026-12-30", "/analytics?start=2026-02-30&end=2026-03-01",
                     "/analytics?start=2026-12-30&end=2026-12-24",
                     "/analytics?start=2025-01-01&end=2026-12-31&group=day"):
            with self.subTest(path=path):
                self.assertEqual(self.get(path).status_code, 422)

    def test_analytics_matches_dashboard_and_excludes_open(self):
        self.session("2026-12-22")
        self.session("2026-12-30")
        self.session("2026-12-29", complete=False)
        expected = dashboard_payload(load_dashboard(self.store, DateRange.parse("2026-12-24", "2026-12-30"), "week"))
        response = self.get("/analytics?" + PERIOD + "&group=week")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), expected)
        self.assertEqual(expected["totals"]["session_count"], 1)
        self.assertEqual(expected["previous_period"]["session_count"], 1)

    def test_empty_analytics_scores_null(self):
        totals = self.get("/analytics?" + PERIOD).json()["totals"]
        self.assertEqual(totals["session_count"], 0)
        self.assertIsNone(totals["score_pct"])
        self.assertIsNone(totals["coverage_pct"])

    def test_read_only_routes(self):
        response = self.client.post(API + "/sessions", json={"session_id":"fake"})
        self.assertEqual(response.status_code, 405)
        self.assertEqual(self.store.recent_sessions(), [])

    def test_html_and_csv_downloads(self):
        self.session("2026-12-30")
        url = "/reports/summary."
        csv_response = self.get(url + "csv?" + PERIOD)
        self.assertEqual(csv_response.status_code, 200)
        self.assertIn("attachment", csv_response.headers["content-disposition"])
        self.assertIn("text/csv", csv_response.headers["content-type"])
        rows = list(csv.DictReader(io.StringIO(csv_response.content.decode("utf-8-sig"))))
        self.assertEqual(len(rows), 7)
        self.assertEqual(rows[-1]["score_pct"], "50.0")
        html_response = self.get(url + "html?" + PERIOD)
        self.assertEqual(html_response.status_code, 200)
        self.assertIn("attachment", html_response.headers["content-disposition"])
        self.assertIn("PostureAI | Analytics report", html_response.text)
        self.assertIn("data:image/png;base64,", html_response.text)

    def test_database_error_is_503_not_path_leak(self):
        with TestClient(create_app(self.root), base_url="http://127.0.0.1") as client:
            with self.assertLogs("posture_ai.api", level="WARNING"):
                response = client.get(API + "/health")
            self.assertEqual(response.status_code, 503)
            self.assertNotIn(str(self.root), response.text)

    def test_versioned_schema_uses_get_only(self):
        paths = self.client.get("/openapi.json").json()["paths"]
        self.assertGreaterEqual(len(paths), 8)
        for name, methods in paths.items():
            self.assertTrue(name.startswith(API))
            self.assertEqual(set(methods), {"get"})


class ReportTests(unittest.TestCase):
    def test_report_pair_and_png_signature(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            store = HistoryStore(root/"db.sqlite3")
            period = DateRange.parse("2026-12-30","2026-12-30")
            data = load_dashboard(store, period)
            directory = write_report_files(data, root/"reports")
            text = (directory/"report.html").read_text(encoding="utf-8")
            self.assertIn("No completed sessions", text)
            self.assertNotIn("<script", text)
            self.assertNotIn("https://", text)
            encoded = re.search(r"data:image/png;base64,([A-Za-z0-9+/=]+)", text).group(1)
            self.assertTrue(base64.b64decode(encoded).startswith(b"\x89PNG\r\n\x1a\n"))
            rows = list(csv.DictReader(io.StringIO((directory/"report.csv").read_text(encoding="utf-8-sig"))))
            self.assertEqual(rows[0]["score_pct"], "")
            self.assertEqual(rows[0]["session_count"], "0")
            self.assertNotEqual(directory, write_report_files(data, root/"reports"))

    def test_dashboard_and_csv_exact_numeric_values(self):
        with tempfile.TemporaryDirectory() as folder:
            store = HistoryStore(Path(folder)/"db.sqlite3")
            t=SessionTracker(store,0,wall_time=datetime(2026,12,30,12,tzinfo=timezone.utc))
            t.observe(0,State.GOOD,"Rule-based")
            t.observe(.5,State.SLOUCH,"Rule-based")
            t.finish(1,"stopped")
            data=load_dashboard(store, DateRange.parse("2026-12-30","2026-12-30"))
            payload=dashboard_payload(data)
            row=next(csv.DictReader(io.StringIO(csv_report(data))))
            self.assertEqual(payload["totals"]["score_pct"], float(row["score_pct"]))
            self.assertEqual(payload["totals"]["elapsed_ms"], int(row["elapsed_ms"]))


class PreferenceTests(unittest.TestCase):
    def test_roundtrip_and_default(self):
        with tempfile.TemporaryDirectory() as root, patch.dict("os.environ", {"POSTUREAI_HOME":root}):
            self.assertEqual(load_alert_preferences(), AlertPreferences())
            prefs = AlertPreferences(False, 30)
            save_alert_preferences(prefs)
            self.assertEqual(load_alert_preferences(), prefs)
            self.assertEqual(json.loads(settings_path().read_text()), {"enabled":False,"cooldown_seconds":30})

    def test_unsafe_values_default(self):
        with tempfile.TemporaryDirectory() as root, patch.dict("os.environ", {"POSTUREAI_HOME":root}):
            for text in ("not json", "[]", '{"enabled":"yes"}', '{"cooldown_seconds":0}', '{"cooldown_seconds":true}'):
                settings_path().write_text(text)
                self.assertEqual(load_alert_preferences(), AlertPreferences())

    def test_preference_validation(self):
        for enabled, cooldown in ((1,2),(True,3),(True,True),(False,-1)):
            with self.assertRaises(ValueError):
                AlertPreferences(enabled, cooldown)

    def test_customized_gate(self):
        gate = AlertGate(AlertPreferences(True,5).cooldown_seconds)
        self.assertTrue(gate.should_alert(State.SLOUCH, 0, True))
        self.assertFalse(gate.should_alert(State.SLOUCH, 4.9, True))
        self.assertTrue(gate.should_alert(State.SLOUCH, 5, True))
        self.assertFalse(gate.should_alert(State.SLOUCH,10,False))


if __name__ == "__main__":
    unittest.main()
