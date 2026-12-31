"""Parameterized, read-only queries for the session API."""
from .analytics import DateRange


def sessions_page(store, period: DateRange, status, limit, offset):
    where = "start_local_date BETWEEN ? AND ?"
    parameters = [period.start.isoformat(), period.end.isoformat()]
    if status != "all":
        where += " AND status=?"
        parameters.append(status)
    with store.connection() as conn:
        conn.execute("BEGIN")
        total = conn.execute("SELECT COUNT(*) FROM sessions WHERE " + where, parameters).fetchone()[0]
        rows = conn.execute("SELECT * FROM session_summary WHERE " + where
                            + " ORDER BY started_at_utc DESC, session_id DESC LIMIT ? OFFSET ?",
                            (*parameters, limit, offset))
        return {"total": total, "limit": limit, "offset": offset, "items": [dict(row) for row in rows]}


def session_detail(store, session_id):
    with store.connection() as conn:
        row = conn.execute("SELECT * FROM session_summary WHERE session_id=?", (session_id,)).fetchone()
        return dict(row) if row else None


def _child_page(store, session_id, limit, offset, *, kind):
    # Select only a fixed internal table/order pair, never a user-provided identifier.
    table, ordering = {"intervals": ("posture_intervals", "start_ms"),
                       "alerts": ("alert_events", "offset_ms")}[kind]
    with store.connection() as conn:
        conn.execute("BEGIN")
        if conn.execute("SELECT 1 FROM sessions WHERE session_id=?", (session_id,)).fetchone() is None:
            return None
        total = conn.execute(f"SELECT COUNT(*) FROM {table} WHERE session_id=?", (session_id,)).fetchone()[0]
        rows = conn.execute(f"SELECT * FROM {table} WHERE session_id=? ORDER BY {ordering} LIMIT ? OFFSET ?",
                            (session_id, limit, offset))
        return {"total": total, "limit": limit, "offset": offset, "items": [dict(row) for row in rows]}


def intervals_page(store, session_id, limit, offset):
    return _child_page(store, session_id, limit, offset, kind="intervals")


def alerts_page(store, session_id, limit, offset):
    return _child_page(store, session_id, limit, offset, kind="alerts")
