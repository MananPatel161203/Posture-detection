"""Self-contained HTML and CSV reports from a single analytics snapshot."""
import base64
import csv
import html
import io
import os
import threading
from dataclasses import asdict
from pathlib import Path
from tempfile import mkdtemp

from matplotlib.backends.backend_agg import FigureCanvasAgg

from .analytics import FIELDS, change_points, compact_duration
from .charts import build_figure
from .dataset import data_dir
from .session import percent_label

RENDER_LOCK = threading.Lock()
CSV_FIELDS = ("start_date", "end_date", *FIELDS, "rule_ms", "score_pct", "coverage_pct")


def totals_payload(totals):
    return {**asdict(totals), "rule_ms": totals.rule_ms,
            "score_pct": totals.score_pct, "coverage_pct": totals.coverage_pct}


def dashboard_payload(data):
    return {
        "start": data.period.start.isoformat(), "end": data.period.end.isoformat(),
        "group": data.grouping, "totals": totals_payload(data.totals),
        "previous_period": totals_payload(data.previous),
        "buckets": [{"start_date": b.start.isoformat(), "end_date": b.end.isoformat(),
                     **totals_payload(b.totals)} for b in data.buckets],
    }


def csv_report(data):
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=CSV_FIELDS)
    writer.writeheader()
    writer.writerows(dashboard_payload(data)["buckets"])
    return stream.getvalue()


def _chart_uri(data):
    # Rendering with Matplotlib in concurrent API worker threads needs a lock.
    with RENDER_LOCK:
        figure = build_figure(data, "Light")
        buffer = io.BytesIO()
        try:
            FigureCanvasAgg(figure).print_png(buffer)
            return "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode("ascii")
        finally:
            figure.clear()
            buffer.close()


def html_report(data):
    """Read and print without a web server, external assets, or JavaScript."""
    t, previous = data.totals, data.previous
    esc = lambda value: html.escape(str(value), quote=True)
    score_change = change_points(t.score_pct, previous.score_pct)
    comparison = ("No comparable previous score" if score_change is None
                  else f"{score_change:+.1f} percentage points vs preceding period")
    cards = (
        ("Posture score", percent_label(t.score_pct), comparison),
        ("Classification coverage", percent_label(t.coverage_pct), f"Previous: {percent_label(previous.coverage_pct)}"),
        ("Camera duration", compact_duration(t.elapsed_ms), f"Previous: {compact_duration(previous.elapsed_ms)}"),
        ("Completed sessions", str(t.session_count), f"Previous: {previous.session_count}"),
    )
    card_html = "".join(f'<section class="kpi"><span>{esc(label)}</span><strong>{esc(value)}</strong>'
                        f'<small>{esc(note)}</small></section>' for label,value,note in cards)
    rows = []
    for b in data.buckets:
        v = b.totals
        bucket = b.start.isoformat() if b.start == b.end else f"{b.start.isoformat()} – {b.end.isoformat()}"
        values = (bucket, v.session_count, compact_duration(v.upright_ms), compact_duration(v.slouch_ms),
                  compact_duration(v.unknown_ms), compact_duration(v.excluded_ms),
                  percent_label(v.score_pct), percent_label(v.coverage_pct), v.alert_count)
        rows.append("<tr>" + "".join(f"<td>{esc(x)}</td>" for x in values) + "</tr>")
    no_data = '<p class="note">No completed sessions in this period. Record sessions to generate meaningful analytics.</p>' if not t.session_count else ""
    chart = _chart_uri(data)
    demo_notice = '<p class="note"><strong>SYNTHETIC DEMO — not actual posture history.</strong></p>' if os.environ.get("POSTUREAI_DEMO") == "1" else ""
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>PostureAI analytics report</title>
<style>
:root{{--ink:#17263a;--muted:#4d6177;--surface:#fff;--bg:#f1f5f9;--accent:#10836a;--line:#dce4ed}}
*{{box-sizing:border-box}}body{{font:15px/1.5 system-ui,Segoe UI,sans-serif;color:var(--ink);background:var(--bg);margin:0}}
main{{max-width:1080px;margin:auto;padding:32px 24px}}header{{border-bottom:2px solid var(--accent);padding-bottom:16px;margin-bottom:20px}}
h1{{font-size:30px;margin:0}}h2{{font-size:19px;margin:20px 0 10px}}p{{margin:6px 0}}.muted,small,.kpi span{{color:var(--muted)}}
.grid{{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px}}.kpi,.panel{{background:var(--surface);border:1px solid var(--line);border-radius:10px;padding:15px}}
.kpi strong{{display:block;font-size:25px}}.kpi small{{display:block;font-size:12px}}.panel{{margin-top:14px}}
img{{display:block;width:100%;height:auto}}.scroll{{overflow:auto}}table{{border-collapse:collapse;width:100%;font-size:13px}}th,td{{padding:9px 8px;border-bottom:1px solid var(--line);text-align:right;white-space:nowrap}}
th:first-child,td:first-child{{text-align:left}}th{{background:#e8eff6}}.note{{color:var(--muted);font-size:13px}}
@media(max-width:720px){{.grid{{grid-template-columns:repeat(2,minmax(0,1fr))}}main{{padding:18px 12px}}}}
@media print{{body{{background:white}}main{{max-width:none;padding:0}}.grid{{grid-template-columns:repeat(4,minmax(0,1fr))}}.panel,.kpi,tr{{break-inside:avoid}}}}
</style></head><body><main>
<header><h1>PostureAI | Analytics report</h1>
<p class="muted">{esc(data.period.start.isoformat())} to {esc(data.period.end.isoformat())} · {esc(data.grouping.capitalize())} grouping · Completed sessions only</p></header>
{demo_notice}<div class="grid">{card_html}</div>{no_data}
<section class="panel"><h2>Score, coverage and posture duration</h2><img src="{chart}" alt="Line chart of posture score and classification coverage; stacked bars show recorded duration by state."></section>
<section class="panel"><h2>Period breakdown</h2>
<p>Upright {esc(compact_duration(t.upright_ms))} · Slouch {esc(compact_duration(t.slouch_ms))} · Unknown {esc(compact_duration(t.unknown_ms))} · Excluded {esc(compact_duration(t.excluded_ms))}</p>
<p>Alert triggers: {t.alert_count} · Slouch episodes: {t.slouch_episodes}</p>
<p>Detector time: Rule {esc(compact_duration(t.rule_ms))} · ML {esc(compact_duration(t.ml_ms))} · Fallback {esc(compact_duration(t.fallback_ms))}</p></section>
<section class="panel"><h2>Bucket details</h2><div class="scroll"><table><thead><tr><th>Period</th><th>Sessions</th><th>Upright</th><th>Slouch</th><th>Unknown</th><th>Excluded</th><th>Score</th><th>Coverage</th><th>Alerts</th></tr></thead><tbody>{''.join(rows)}</tbody></table></div></section>
<p class="note">Score = upright / classified time. Coverage = classified / non-excluded time. Undefined scores are not zero. Sessions are assigned their local start date. Results summarize detector output, not medical assessment. This report contains private local history.</p>
</main></body></html>"""


def write_report_files(data, directory=None):
    """Store HTML and CSV together in a unique local folder."""
    root = Path(directory) if directory is not None else data_dir() / "reports"
    root.mkdir(parents=True, exist_ok=True)
    folder = Path(mkdtemp(prefix="postureai-report-", dir=root))
    html_path, csv_path = folder / "report.html", folder / "report.csv"
    try:
        html_path.write_text(html_report(data), encoding="utf-8")
        csv_path.write_text(csv_report(data), encoding="utf-8-sig", newline="")
    except Exception:
        html_path.unlink(missing_ok=True)
        csv_path.unlink(missing_ok=True)
        folder.rmdir()
        raise
    return folder
