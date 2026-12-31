"""Local read-only REST API. Start through serve_api.py (loopback only)."""
import logging
import sqlite3
from copy import deepcopy
from functools import lru_cache
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Path as ApiPath, Query, Request
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import __version__
from .analytics import DateRange, MAX_DAYS, load_dashboard
from .api_models import (AlertPage, AnalyticsResponse, FilterStatus, Group, HealthResponse,
                         IntervalPage, SessionPage, SessionResponse)
from .api_queries import alerts_page, intervals_page, session_detail, sessions_page
from .reports import csv_report, dashboard_payload, html_report
from .storage import HistoryStore

LOG = logging.getLogger(__name__)
PREFIX = "/api/v1"
SessionId = Annotated[str, ApiPath(pattern="^[0-9a-f]{32}$", description="Session identifier from the session list.")]
Limit = Annotated[int, Query(ge=1, le=200)]
ChildLimit = Annotated[int, Query(ge=1, le=1000)]
Offset = Annotated[int, Query(ge=0, le=1000000)]

# A local, dependency-free API explorer for environments without Swagger static assets.
# This page never loads remote Javascript; the normal installed UI is Swagger.
EXPLORER = r"""<!doctype html><html lang="en"><head><meta charset="utf-8"><title>PostureAI API</title>
<meta name="viewport" content="width=device-width,initial-scale=1">
<style>body{font:16px/1.6 system-ui;color:#17263a;background:#f1f5f9;max-width:950px;margin:28px auto;padding:0 18px}
section{background:white;padding:20px;border:1px solid #dce4ed;border-radius:12px}input{width:min(95%,680px);padding:9px;font:inherit}button{padding:9px;background:#147b60;color:white;border:0;border-radius:5px}pre{background:#101722;color:#e8eef5;white-space:pre-wrap;overflow-wrap:anywhere;padding:14px;min-height:100px;border-radius:8px}a{color:#176cc1}</style></head><body>
<h1>PostureAI local API</h1><p>Use this offline API explorer or read the <a href="/openapi.json">OpenAPI schema</a>.</p>
<section><h2>Run a read-only request</h2><p>Examples: <a href="/api/v1/health">Health</a> · <a href="/api/v1/sessions">Sessions</a> · <a href="/api/v1/analytics?days=7&amp;group=day">Analytics</a></p>
<label for="path">GET endpoint and query</label><br><input id="path" value="/api/v1/analytics?days=7&amp;group=day"><button id="send">Send</button><pre id="result">Choose an endpoint and press Send.</pre></section>
<script>document.getElementById('send').addEventListener('click',async()=>{const p=document.getElementById('path').value;const o=document.getElementById('result');if(!p.startsWith('/api/v1/')){o.textContent='Use a local /api/v1/ endpoint.';return}try{const r=await fetch(p,{cache:'no-store'});const t=await r.text();let body=t;try{body=JSON.stringify(JSON.parse(t),null,2)}catch{}o.textContent=r.status+' '+r.statusText+'\n'+body}catch(e){o.textContent=String(e)}});</script>
</body></html>"""


def swagger_compatible_schema(schema):
    """Adapt the Day 5 OpenAPI document for the bundled Swagger 3.x viewer.

    Keep FastAPI's canonical OpenAPI 3.1 document unchanged. The schemas
    used by these endpoints only need nullable primitives and literal
    values converted to their OpenAPI 3.0 equivalents.
    """
    result = deepcopy(schema)
    if result.get("openapi", "").startswith("3.0."):
        return result

    def convert(node):
        if isinstance(node, list):
            for value in node:
                convert(value)
        elif isinstance(node, dict):
            choices = node.get("anyOf")
            if isinstance(choices, list) and len(choices) == 2:
                non_null = [choice for choice in choices if choice != {"type": "null"}]
                if (len(non_null) == 1 and set(non_null[0]) == {"type"}
                        and non_null[0]["type"] in {"string", "number", "integer", "boolean"}):
                    node.pop("anyOf")
                    node.update(non_null[0], nullable=True)
            if "const" in node:
                node["enum"] = [node.pop("const")]
            for value in node.values():
                convert(value)

    convert(result)
    result["openapi"] = "3.0.3"
    return result


def parse_period(days, start, end):
    try:
        if (start is None) != (end is None):
            raise ValueError("Supply both start and end dates.")
        return DateRange.parse(start, end) if start is not None else DateRange.recent(days)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


def period_query(
    days: Annotated[int, Query(ge=1, le=MAX_DAYS, description="Recent days if start/end are not supplied.")] = 7,
    start: Annotated[str | None, Query(description="Inclusive local start date, YYYY-MM-DD.")] = None,
    end: Annotated[str | None, Query(description="Inclusive local end date, YYYY-MM-DD.")] = None,
):
    return parse_period(days, start, end)


def session_period_query(
    days: Annotated[int, Query(ge=1, le=MAX_DAYS)] = 30,
    start: Annotated[str | None, Query()] = None,
    end: Annotated[str | None, Query()] = None,
):
    return parse_period(days, start, end)


def create_app(database=None, *, swagger_assets=None):
    app = FastAPI(title="PostureAI Local Analytics API", version=__version__,
                  description="Read-only local session analytics. Millisecond duration fields end in _ms. "
                              "Score is the upright share of classified time, not medical assessment.",
                  docs_url=None, redoc_url=None)
    # Reject non-loopback hostnames, including DNS-rebinding hostnames.
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"], www_redirect=False)

    @app.middleware("http")
    async def no_cache(request: Request, call_next):
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        return response

    @lru_cache(maxsize=1)
    def get_store():
        try:
            return HistoryStore(database)
        except (OSError, sqlite3.Error, ValueError) as exc:
            LOG.warning("Could not initialize history: %s", exc)
            raise HTTPException(status_code=503, detail="Local history database unavailable.") from exc

    @app.exception_handler(sqlite3.Error)
    @app.exception_handler(OSError)
    async def database_unavailable(_request, exc):
        LOG.warning("Local history or report unavailable: %s", exc)
        return JSONResponse(status_code=503, content={"detail": "Local history or report unavailable."})

    def dashboard(period, group):
        try:
            return load_dashboard(get_store(), period, group)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    # Self-host Swagger UI assets from the installed package. Do not load CDN scripts
    # into the local data origin. Fallback explorer works without the optional bundle.
    if swagger_assets is None:
        try:
            from swagger_ui_bundle import swagger_ui_path
            swagger_assets = swagger_ui_path
        except ImportError:
            swagger_assets = None
    asset_dir = Path(swagger_assets) if swagger_assets else None
    has_swagger = bool(asset_dir and (asset_dir / "swagger-ui-bundle.js").is_file()
                       and (asset_dir / "swagger-ui.css").is_file())
    if has_swagger:
        app.mount("/_docs", StaticFiles(directory=asset_dir), name="swagger-assets")

    @app.get("/", include_in_schema=False)
    def root():
        return RedirectResponse("/docs")

    @app.get("/docs", include_in_schema=False)
    def docs():
        if has_swagger:
            return get_swagger_ui_html(
                openapi_url="/openapi-3.0.json", title="PostureAI API docs",
                swagger_js_url="/_docs/swagger-ui-bundle.js",
                swagger_css_url="/_docs/swagger-ui.css",
                swagger_favicon_url="data:,",
                swagger_ui_parameters={"validatorUrl": None, "persistAuthorization": False},
            )
        return HTMLResponse(EXPLORER)

    @app.get("/openapi-3.0.json", include_in_schema=False)
    def legacy_openapi():
        return JSONResponse(swagger_compatible_schema(app.openapi()))

    @app.get("/explorer", include_in_schema=False)
    def explorer():
        return HTMLResponse(EXPLORER)

    @app.get(PREFIX + "/health", response_model=HealthResponse, tags=["System"])
    def health():
        with get_store().connection() as conn:
            conn.execute("SELECT 1 FROM sessions LIMIT 1").fetchone()
        return {"status": "ok", "application": "PostureAI", "version": __version__, "database": "ready"}

    @app.get(PREFIX + "/sessions", response_model=SessionPage, tags=["Sessions"])
    def sessions(period: Annotated[DateRange, Depends(session_period_query)],
                 status: FilterStatus = "all", limit: Limit = 50, offset: Offset = 0):
        return sessions_page(get_store(), period, status, limit, offset)

    @app.get(PREFIX + "/sessions/{session_id}", response_model=SessionResponse, tags=["Sessions"])
    def get_session(session_id: SessionId):
        result = session_detail(get_store(), session_id)
        if result is None:
            raise HTTPException(status_code=404, detail="Session not found.")
        return result

    @app.get(PREFIX + "/sessions/{session_id}/intervals", response_model=IntervalPage, tags=["Sessions"])
    def get_intervals(session_id: SessionId, limit: ChildLimit = 100, offset: Offset = 0):
        result = intervals_page(get_store(), session_id, limit, offset)
        if result is None:
            raise HTTPException(status_code=404, detail="Session not found.")
        return result

    @app.get(PREFIX + "/sessions/{session_id}/alerts", response_model=AlertPage, tags=["Sessions"])
    def get_alerts(session_id: SessionId, limit: ChildLimit = 100, offset: Offset = 0):
        result = alerts_page(get_store(), session_id, limit, offset)
        if result is None:
            raise HTTPException(status_code=404, detail="Session not found.")
        return result

    @app.get(PREFIX + "/analytics", response_model=AnalyticsResponse, tags=["Analytics"])
    def analytics(period: Annotated[DateRange, Depends(period_query)], group: Group = "day"):
        return dashboard_payload(dashboard(period, group))

    @app.get(PREFIX + "/reports/summary.html", response_class=HTMLResponse, tags=["Reports"])
    def report_html(period: Annotated[DateRange, Depends(period_query)], group: Group = "day"):
        body = html_report(dashboard(period, group))
        return HTMLResponse(body, headers={"Content-Disposition":
            f'attachment; filename="postureai-{period.start}-{period.end}.html"'})

    @app.get(PREFIX + "/reports/summary.csv", response_class=Response, tags=["Reports"],
             responses={200: {"content": {"text/csv": {"schema": {"type": "string"}}}}})
    def report_csv(period: Annotated[DateRange, Depends(period_query)], group: Group = "day"):
        body = csv_report(dashboard(period, group))
        return Response("\ufeff" + body, media_type="text/csv",
                        headers={"Content-Disposition": f'attachment; filename="postureai-{period.start}-{period.end}.csv"'})

    return app


app = create_app()
