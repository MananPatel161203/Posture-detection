"""Monotonic-time session tracker; coalesced intervals, no frame storage."""
import math
from collections import Counter
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from .engine import State

SOURCE_MAP = {"Rule-based": "rule", "ML model": "ml", "Rule fallback": "fallback"}


def time_label(ms):
    seconds = max(0, int(ms) // 1000)
    return f"{seconds // 3600:02d}:{seconds // 60 % 60:02d}:{seconds % 60:02d}"


def percent_label(value):
    return "—" if value is None else f"{value:.0f}%"


class SessionTracker:
    def __init__(self, store, now, *, wall_time=None, flush_ms=5000, max_gap_ms=750):
        if not math.isfinite(now) or flush_ms <= 0 or max_gap_ms <= 0:
            raise ValueError("Invalid session clock or timing configuration.")
        self.store = store
        self.session_id = uuid4().hex
        self.start_clock = now
        self.wall_time = wall_time or datetime.now().astimezone()
        if self.wall_time.tzinfo is None:
            raise ValueError("Wall time must include a time zone.")
        self.start_utc = self.wall_time.astimezone(timezone.utc)
        self.last_ms = 0
        self.last_flush_ms = 0
        self.flush_ms = flush_ms
        self.max_gap_ms = max_gap_ms
        self.current = ("unknown", "none")
        self.pending = []
        self.pending_alerts = []
        self.totals = Counter()
        self.alert_count = 0
        self.closed = False
        self.store.begin(self.session_id, self.start_utc.isoformat(), self.wall_time.date().isoformat())

    def _offset(self, now):
        if self.closed:
            raise ValueError("Session already completed.")
        if not math.isfinite(now):
            raise ValueError("Non-finite clock value.")
        offset = int(round((now - self.start_clock) * 1000))
        if offset < self.last_ms:
            raise ValueError("Monotonic session clock moved backward.")
        return offset

    def _advance(self, now):
        offset = self._offset(now)
        if offset > self.last_ms:
            state, source = self.current
            # Do not extrapolate a stale classification across a frame gap.
            if offset - self.last_ms > self.max_gap_ms:
                state, source = "unknown", "none"
            interval = (self.last_ms, offset, state, source)
            if self.pending and self.pending[-1][1] == self.last_ms and self.pending[-1][2:] == interval[2:]:
                self.pending[-1] = (self.pending[-1][0], offset, state, source)
            else:
                self.pending.append(interval)
            self.totals[state] += offset - self.last_ms
            self.last_ms = offset
        return offset

    def observe(self, now, state=None, source=None, *, excluded=None, alert=False):
        offset = self._advance(now)
        if excluded is not None:
            if excluded not in ("calibration", "training"):
                raise ValueError("Invalid exclusion reason.")
            self.current = ("excluded", excluded)
        elif state in (State.GOOD, State.SLOUCH) and source in SOURCE_MAP:
            self.current = ("upright" if state == State.GOOD else "slouch", SOURCE_MAP[source])
        else:
            self.current = ("unknown", "none")
        if alert and self.current[0] == "slouch":
            self.pending_alerts.append((offset, self.current[1]))
            self.alert_count += 1
        if offset - self.last_flush_ms >= self.flush_ms:
            self.flush()

    def flush(self):
        if self.closed:
            raise ValueError("Session already completed.")
        if self.pending or self.pending_alerts:
            self.store.checkpoint(self.session_id, self.pending, self.pending_alerts, self.last_ms)
            self.pending.clear()
            self.pending_alerts.clear()
        self.last_flush_ms = self.last_ms

    def finish(self, now, reason):
        if self.closed:
            return
        self._advance(now)
        ended = self.start_utc + timedelta(milliseconds=self.last_ms)
        self.store.checkpoint(self.session_id, self.pending, self.pending_alerts, self.last_ms,
                              ended_at=ended.isoformat(), reason=reason)
        self.pending.clear()
        self.pending_alerts.clear()
        self.closed = True

    def snapshot(self):
        upright, slouch = self.totals["upright"], self.totals["slouch"]
        classified = upright + slouch
        eligible = self.last_ms - self.totals["excluded"]
        return {
            "elapsed_ms": self.last_ms, "upright_ms": upright, "slouch_ms": slouch,
            "unknown_ms": self.totals["unknown"], "excluded_ms": self.totals["excluded"],
            "classified_ms": classified, "alert_count": self.alert_count,
            "score_pct": 100 * upright / classified if classified else None,
            "coverage_pct": 100 * classified / eligible if eligible else None,
        }
