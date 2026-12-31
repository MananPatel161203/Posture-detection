"""Generate private, self-contained HTML and CSV reports from saved sessions."""
import argparse
import sqlite3
import sys
from pathlib import Path

from posture_ai.analytics import DateRange, GROUPS, load_dashboard
from posture_ai.reports import write_report_files
from posture_ai.storage import HistoryStore


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--days", type=int, default=7)
    parser.add_argument("--start", help="YYYY-MM-DD")
    parser.add_argument("--end", help="YYYY-MM-DD")
    parser.add_argument("--group", choices=GROUPS, default="day")
    parser.add_argument("--output", type=Path, help="Optional parent folder outside repository.")
    args = parser.parse_args()
    try:
        if bool(args.start) != bool(args.end):
            raise ValueError("Supply both --start and --end.")
        period = DateRange.parse(args.start, args.end) if args.start else DateRange.recent(args.days)
        data = load_dashboard(HistoryStore(), period, args.group)
        folder = write_report_files(data, args.output)
        print(f"Completed sessions: {data.totals.session_count}")
        print(f"HTML report: {folder / 'report.html'}")
        print(f"CSV report:  {folder / 'report.csv'}")
        print("Open report.html in your browser; print to PDF if desired.")
        return 0
    except (OSError, sqlite3.Error, ValueError) as exc:
        print(f"Report unavailable: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
