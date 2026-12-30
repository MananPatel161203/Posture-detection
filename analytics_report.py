"""Print date-filtered dashboard KPIs and bucket data without opening the GUI."""
import argparse
import json
import sqlite3
import sys
from dataclasses import asdict

from posture_ai.analytics import DateRange, load_dashboard, GROUPS
from posture_ai.storage import HistoryStore


def summary(totals):
    return {**asdict(totals), "score_pct": totals.score_pct, "coverage_pct": totals.coverage_pct,
            "rule_ms": totals.rule_ms}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--days", type=int, default=7)
    p.add_argument("--start", help="YYYY-MM-DD")
    p.add_argument("--end", help="YYYY-MM-DD")
    p.add_argument("--group", choices=GROUPS, default="day")
    args = p.parse_args()
    try:
        if bool(args.start) != bool(args.end):
            raise ValueError("Supply both --start and --end for custom dates.")
        period = DateRange.parse(args.start, args.end) if args.start else DateRange.recent(args.days)
        result = load_dashboard(HistoryStore(), period, args.group)
        print(json.dumps({
            "start": period.start.isoformat(), "end": period.end.isoformat(),
            "group": result.grouping, "totals": summary(result.totals),
            "previous_period": summary(result.previous),
            "buckets": [{"start": b.start.isoformat(), "end": b.end.isoformat(), **summary(b.totals)}
                        for b in result.buckets],
        }, indent=2))
        return 0
    except (OSError, sqlite3.Error, ValueError) as exc:
        print(f"Analytics unavailable: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
