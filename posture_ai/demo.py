"""Isolated, explicitly synthetic history for screenshots. Never seed user data."""
import os
import random
from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory

from .storage import HistoryStore


def seed_demo_history(directory, today=None):
    """Create a new demo database. Refuse to reuse an existing history file."""
    directory = Path(directory)
    path = directory / "posture_history_v1.sqlite3"
    if path.exists():
        raise FileExistsError("Demo history requires a fresh database.")
    store = HistoryStore(path)
    today = today or date.today()
    rng = random.Random(42)
    for days_ago in range(14, 0, -1):
        day = today - timedelta(days=days_ago)
        for index in range(2):
            start = datetime(day.year, day.month, day.day, 10 + index * 4).astimezone()
            start_utc = start.astimezone(timezone.utc)
            session_id = f"{days_ago:016x}{index:016x}"
            store.begin(session_id, start_utc.isoformat(), day.isoformat())
            # Illustrative, not inferred from images or an actual person.
            upright = (7 + rng.randint(0, 6)) * 60_000
            slouch = (1 + rng.randint(0, 4)) * 60_000
            unknown = (10 + rng.randint(0, 20)) * 1_000
            excluded = 5_000
            cursor = 0
            intervals = []
            for length, state, source in (
                (excluded, "excluded", "calibration"),
                (upright // 2, "upright", "rule"),
                (slouch, "slouch", "rule"),
                (upright - upright // 2, "upright", "rule"),
                (unknown, "unknown", "none"),
            ):
                intervals.append((cursor, cursor + length, state, source))
                cursor += length
            alert_offset = excluded + upright // 2
            store.checkpoint(session_id, intervals, [(alert_offset, "rule")], cursor,
                             ended_at=(start_utc + timedelta(milliseconds=cursor)).isoformat(),
                             reason="synthetic demo")
    return path


@contextmanager
def demo_home():
    """Run demo in a new, disposable data home, restoring the environment afterward."""
    with TemporaryDirectory(prefix="postureai-demo-") as directory:
        seed_demo_history(directory)
        previous = {key: os.environ.get(key) for key in ("POSTUREAI_HOME", "POSTUREAI_DEMO")}
        os.environ.update({"POSTUREAI_HOME": directory, "POSTUREAI_DEMO": "1"})
        try:
            yield Path(directory)
        finally:
            for key, value in previous.items():
                if value is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = value
