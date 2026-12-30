"""Read-only, date-filtered analytics over the existing SQLite views."""
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Iterable

MAX_DAYS = 3660
MAX_BUCKETS = 366
GROUPS = ("day", "week", "month")
FIELDS = (
    "session_count", "elapsed_ms", "upright_ms", "slouch_ms", "unknown_ms",
    "excluded_ms", "classified_ms", "ml_ms", "fallback_ms", "slouch_episodes", "alert_count",
)


@dataclass(frozen=True)
class DateRange:
    start: date
    end: date

    def __post_init__(self):
        if self.end < self.start:
            raise ValueError("End date must not be before start date.")
        if self.days > MAX_DAYS:
            raise ValueError(f"Select at most {MAX_DAYS} days.")

    @property
    def days(self):
        return (self.end - self.start).days + 1

    @classmethod
    def parse(cls, start, end):
        try:
            if len(start) != 10 or len(end) != 10:
                raise ValueError
            a, b = date.fromisoformat(start), date.fromisoformat(end)
            if a.isoformat() != start or b.isoformat() != end:
                raise ValueError
        except (TypeError, ValueError):
            raise ValueError("Use dates in YYYY-MM-DD format.") from None
        return cls(a, b)

    @classmethod
    def recent(cls, days, today=None):
        today = today or date.today()
        if not 1 <= days <= MAX_DAYS:
            raise ValueError(f"Choose 1 to {MAX_DAYS} days.")
        return cls(today - timedelta(days=days - 1), today)

    def previous(self):
        try:
            return DateRange(self.start - timedelta(days=self.days), self.start - timedelta(days=1))
        except OverflowError:
            raise ValueError("Start date is too early for a comparison range.") from None


@dataclass(frozen=True)
class Totals:
    session_count: int = 0
    elapsed_ms: int = 0
    upright_ms: int = 0
    slouch_ms: int = 0
    unknown_ms: int = 0
    excluded_ms: int = 0
    classified_ms: int = 0
    ml_ms: int = 0
    fallback_ms: int = 0
    slouch_episodes: int = 0
    alert_count: int = 0

    @property
    def score_pct(self):
        return 100 * self.upright_ms / self.classified_ms if self.classified_ms else None

    @property
    def coverage_pct(self):
        eligible = self.elapsed_ms - self.excluded_ms
        return 100 * self.classified_ms / eligible if eligible > 0 else None

    @property
    def rule_ms(self):
        return self.classified_ms - self.ml_ms - self.fallback_ms

    def add(self, other):
        return Totals(**{name: getattr(self, name) + getattr(other, name) for name in FIELDS})

    @classmethod
    def from_row(cls, row):
        return cls(**{name: int(row[name] or 0) for name in FIELDS})


@dataclass(frozen=True)
class Bucket:
    start: date
    end: date
    totals: Totals


@dataclass(frozen=True)
class DashboardData:
    period: DateRange
    grouping: str
    totals: Totals
    previous: Totals
    buckets: tuple[Bucket, ...]


def bucket_bounds(day, grouping):
    if grouping == "day":
        return day, day
    if grouping == "week":
        start = day - timedelta(days=day.weekday())
        return start, start + timedelta(days=min(6, (date.max - start).days))
    if grouping == "month":
        start = day.replace(day=1)
        if start.year == 9999 and start.month == 12:
            return start, date.max
        next_month = start.replace(year=start.year + 1, month=1) if start.month == 12 else start.replace(month=start.month + 1)
        return start, next_month - timedelta(days=1)
    raise ValueError("Grouping must be day, week or month.")


def rollup(rows: Iterable, period: DateRange, grouping: str):
    """Fill missing buckets with zero time but undefined score, never fabricated scores."""
    if grouping not in GROUPS:
        raise ValueError("Grouping must be day, week or month.")
    by_bucket = {}
    total = Totals()
    for row in rows:
        day = date.fromisoformat(row["local_date"])
        if not period.start <= day <= period.end:
            continue
        start, _ = bucket_bounds(day, grouping)
        data = Totals.from_row(row)
        by_bucket[start] = by_bucket.get(start, Totals()).add(data)
        total = total.add(data)
    buckets = []
    day = period.start
    while day <= period.end:
        start, end = bucket_bounds(day, grouping)
        buckets.append(Bucket(max(start, period.start), min(end, period.end),
                              by_bucket.get(start, Totals())))
        if end >= period.end:
            break
        day = end + timedelta(days=1)
    return total, tuple(buckets)


def load_dashboard(store, period: DateRange, grouping="day"):
    """Load current and previous periods inside a single read snapshot."""
    previous = period.previous()
    with store.connection() as conn:
        conn.execute("BEGIN")
        def select(r):
            return list(conn.execute(
                "SELECT * FROM daily_summary WHERE local_date BETWEEN ? AND ? ORDER BY local_date",
                (r.start.isoformat(), r.end.isoformat())))
        rows, before_rows = select(period), select(previous)
    total, buckets = rollup(rows, period, grouping)
    if len(buckets) > MAX_BUCKETS:
        raise ValueError(f"Too many chart buckets. Choose Week or Month (maximum {MAX_BUCKETS}).")
    before, _ = rollup(before_rows, previous, grouping)
    return DashboardData(period, grouping, total, before, buckets)


def change_points(current, previous):
    if current is None or previous is None:
        return None
    return current - previous


def compact_duration(ms):
    seconds = int(ms) // 1000
    hours, minutes = divmod(seconds // 60, 60)
    if hours:
        return f"{hours}h {minutes:02d}m"
    if minutes:
        return f"{minutes}m {seconds % 60:02d}s"
    return f"{seconds}s"
