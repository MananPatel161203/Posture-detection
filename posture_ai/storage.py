"""Versioned local SQLite history, SQL aggregation and snapshot CSV export."""
import csv
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from tempfile import mkdtemp

from .dataset import data_dir

VERSION = 1
SCHEMA = """
CREATE TABLE IF NOT EXISTS sessions (
    session_id TEXT PRIMARY KEY,
    started_at_utc TEXT NOT NULL,
    start_local_date TEXT NOT NULL,
    ended_at_utc TEXT,
    status TEXT NOT NULL DEFAULT 'open' CHECK(status IN ('open','complete')),
    stop_reason TEXT,
    elapsed_ms INTEGER NOT NULL DEFAULT 0 CHECK(elapsed_ms >= 0),
    CHECK((status='open' AND ended_at_utc IS NULL AND stop_reason IS NULL)
       OR (status='complete' AND ended_at_utc IS NOT NULL AND stop_reason IS NOT NULL))
);
CREATE TABLE IF NOT EXISTS posture_intervals (
    session_id TEXT NOT NULL REFERENCES sessions(session_id) ON DELETE CASCADE,
    start_ms INTEGER NOT NULL CHECK(start_ms >= 0),
    end_ms INTEGER NOT NULL CHECK(end_ms > start_ms),
    posture TEXT NOT NULL CHECK(posture IN ('upright','slouch','unknown','excluded')),
    source TEXT NOT NULL CHECK(source IN ('rule','ml','fallback','none','calibration','training')),
    CHECK((posture IN ('upright','slouch') AND source IN ('rule','ml','fallback'))
       OR (posture='unknown' AND source='none')
       OR (posture='excluded' AND source IN ('calibration','training'))),
    PRIMARY KEY(session_id, start_ms)
);
CREATE TABLE IF NOT EXISTS alert_events (
    session_id TEXT NOT NULL REFERENCES sessions(session_id) ON DELETE CASCADE,
    offset_ms INTEGER NOT NULL CHECK(offset_ms >= 0),
    source TEXT NOT NULL CHECK(source IN ('rule','ml','fallback')),
    PRIMARY KEY(session_id, offset_ms)
);
CREATE INDEX IF NOT EXISTS idx_sessions_date ON sessions(start_local_date, status);
CREATE INDEX IF NOT EXISTS idx_sessions_started ON sessions(started_at_utc);

CREATE VIEW IF NOT EXISTS session_summary AS
WITH intervals AS (
    SELECT session_id,
           SUM(CASE WHEN posture='upright' THEN end_ms-start_ms ELSE 0 END) AS upright_ms,
           SUM(CASE WHEN posture='slouch' THEN end_ms-start_ms ELSE 0 END) AS slouch_ms,
           SUM(CASE WHEN posture='unknown' THEN end_ms-start_ms ELSE 0 END) AS unknown_ms,
           SUM(CASE WHEN posture='excluded' THEN end_ms-start_ms ELSE 0 END) AS excluded_ms,
           SUM(CASE WHEN posture IN ('upright','slouch') AND source='ml'
                    THEN end_ms-start_ms ELSE 0 END) AS ml_ms,
           SUM(CASE WHEN posture IN ('upright','slouch') AND source='fallback'
                    THEN end_ms-start_ms ELSE 0 END) AS fallback_ms
    FROM posture_intervals GROUP BY session_id
), ordered AS (
    SELECT session_id, posture, start_ms,
           LAG(posture) OVER(PARTITION BY session_id ORDER BY start_ms) AS previous_posture,
           LAG(end_ms) OVER(PARTITION BY session_id ORDER BY start_ms) AS previous_end
    FROM posture_intervals
), episodes AS (
    SELECT session_id, SUM(CASE WHEN posture='slouch'
                         AND (previous_posture IS NULL OR previous_posture!='slouch'
                         OR previous_end!=start_ms) THEN 1 ELSE 0 END) AS slouch_episodes
    FROM ordered GROUP BY session_id
), alerts AS (
    SELECT session_id, COUNT(*) AS alert_count FROM alert_events GROUP BY session_id
), totals AS (
    SELECT s.*,
           COALESCE(i.upright_ms,0) AS upright_ms, COALESCE(i.slouch_ms,0) AS slouch_ms,
           COALESCE(i.unknown_ms,0) AS unknown_ms, COALESCE(i.excluded_ms,0) AS excluded_ms,
           COALESCE(i.ml_ms,0) AS ml_ms, COALESCE(i.fallback_ms,0) AS fallback_ms,
           COALESCE(e.slouch_episodes,0) AS slouch_episodes,
           COALESCE(a.alert_count,0) AS alert_count
    FROM sessions s LEFT JOIN intervals i USING(session_id)
    LEFT JOIN episodes e USING(session_id) LEFT JOIN alerts a USING(session_id)
)
SELECT *, upright_ms+slouch_ms AS classified_ms,
       100.0*upright_ms/NULLIF(upright_ms+slouch_ms,0) AS score_pct,
       100.0*(upright_ms+slouch_ms)/NULLIF(elapsed_ms-excluded_ms,0) AS coverage_pct
FROM totals;

CREATE VIEW IF NOT EXISTS daily_summary AS
SELECT start_local_date AS local_date, COUNT(*) AS session_count,
       SUM(elapsed_ms) AS elapsed_ms, SUM(upright_ms) AS upright_ms,
       SUM(slouch_ms) AS slouch_ms, SUM(unknown_ms) AS unknown_ms,
       SUM(excluded_ms) AS excluded_ms, SUM(classified_ms) AS classified_ms,
       SUM(ml_ms) AS ml_ms, SUM(fallback_ms) AS fallback_ms,
       SUM(slouch_episodes) AS slouch_episodes, SUM(alert_count) AS alert_count,
       100.0*SUM(upright_ms)/NULLIF(SUM(classified_ms),0) AS score_pct,
       100.0*SUM(classified_ms)/NULLIF(SUM(elapsed_ms)-SUM(excluded_ms),0) AS coverage_pct
FROM session_summary WHERE status='complete'
GROUP BY start_local_date;

PRAGMA user_version=1;
"""
EXPORTS = (
    ("sessions.csv", "SELECT * FROM session_summary ORDER BY started_at_utc, session_id"),
    ("daily_summary.csv", "SELECT * FROM daily_summary ORDER BY local_date"),
    ("posture_intervals.csv", "SELECT * FROM posture_intervals ORDER BY session_id, start_ms"),
    ("alert_events.csv", "SELECT * FROM alert_events ORDER BY session_id, offset_ms"),
)


def database_path():
    return data_dir() / "posture_history_v1.sqlite3"


class HistoryStore:
    """Every write is transactional; checkpoint batches are all-or-nothing."""
    def __init__(self, path=None):
        self.path = Path(path) if path is not None else database_path()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connection() as conn:
            version = conn.execute("PRAGMA user_version").fetchone()[0]
            if version == 0:
                conn.executescript("BEGIN;\n" + SCHEMA + "\nCOMMIT;")
            elif version != VERSION:
                raise ValueError(f"Unsupported history database version {version}.")
            conn.execute("PRAGMA journal_mode=WAL")

    @contextmanager
    def connection(self):
        conn = sqlite3.connect(self.path, timeout=.5)
        conn.row_factory = sqlite3.Row
        try:
            conn.execute("PRAGMA foreign_keys=ON")
            with conn:
                yield conn
        finally:
            conn.close()

    def begin(self, session_id, started_at, local_date):
        with self.connection() as conn:
            conn.execute(
                "INSERT INTO sessions(session_id,started_at_utc,start_local_date) VALUES(?,?,?)",
                (session_id, started_at, local_date),
            )

    def checkpoint(self, session_id, intervals, alerts, elapsed_ms, *, ended_at=None, reason=None):
        """Persist contiguous intervals and optional alert triggers, then update session."""
        with self.connection() as conn:
            # Acquire write lock before looking at the previous checkpoint.
            conn.execute("BEGIN IMMEDIATE")
            session = conn.execute(
                "SELECT elapsed_ms,status FROM sessions WHERE session_id=?", (session_id,)
            ).fetchone()
            if session is None or session["status"] != "open":
                raise ValueError("Session is missing or already complete.")
            cursor_ms = session["elapsed_ms"]
            for start, end, posture, source in intervals:
                if start != cursor_ms or end <= start:
                    raise ValueError("Checkpoint intervals must be positive and contiguous.")
                cursor_ms = end
            if cursor_ms != elapsed_ms:
                raise ValueError("Session elapsed time must match checkpoint intervals.")
            if any(offset < session["elapsed_ms"] or offset > elapsed_ms for offset, _ in alerts):
                raise ValueError("Alert offset outside checkpoint.")
            conn.executemany(
                "INSERT INTO posture_intervals VALUES(?,?,?,?,?)",
                ((session_id, *interval) for interval in intervals),
            )
            conn.executemany(
                "INSERT INTO alert_events VALUES(?,?,?)", ((session_id, *alert) for alert in alerts)
            )
            if (ended_at is None) != (reason is None):
                raise ValueError("Completion requires both an end time and reason.")
            conn.execute(
                "UPDATE sessions SET elapsed_ms=?, status=?, ended_at_utc=?, stop_reason=? WHERE session_id=?",
                (elapsed_ms, "complete" if ended_at else "open", ended_at, reason, session_id),
            )

    def recent_sessions(self, limit=100):
        with self.connection() as conn:
            return [dict(row) for row in conn.execute(
                "SELECT * FROM session_summary ORDER BY started_at_utc DESC, session_id DESC LIMIT ?",
                (max(1, int(limit)),),
            )]

    def daily(self, limit=30):
        with self.connection() as conn:
            return [dict(row) for row in conn.execute(
                "SELECT * FROM daily_summary ORDER BY local_date DESC LIMIT ?",
                (max(1, int(limit)),),
            )]

    def export(self, directory=None):
        """Use one read snapshot for all CSVs; return unique export directory."""
        root = Path(directory) if directory is not None else data_dir() / "exports"
        root.mkdir(parents=True, exist_ok=True)
        folder = Path(mkdtemp(prefix="postureai-", dir=root))
        try:
            with self.connection() as conn:
                conn.execute("BEGIN")
                for filename, query in EXPORTS:
                    cursor = conn.execute(query)
                    with (folder / filename).open("w", encoding="utf-8-sig", newline="") as handle:
                        writer = csv.writer(handle)
                        writer.writerow([col[0] for col in cursor.description])
                        writer.writerows(cursor)
        except Exception:
            # Do not leave a partially written export appearing complete.
            for filename, _ in EXPORTS:
                (folder / filename).unlink(missing_ok=True)
            folder.rmdir()
            raise
        return folder
