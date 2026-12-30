"""Inspect or export local PostureAI history without opening the camera."""
import argparse
import sqlite3
import sys
from pathlib import Path

from posture_ai.storage import HistoryStore, database_path
from posture_ai.session import percent_label, time_label


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--summary", action="store_true", help="Show completed daily aggregates.")
    parser.add_argument("--export", action="store_true", help="Export four CSV snapshots to local storage.")
    parser.add_argument("--output", type=Path, help="Optional parent directory for exports.")
    parser.add_argument("--limit", type=int, default=30, help="Maximum rows displayed.")
    args = parser.parse_args()
    try:
        store = HistoryStore()
        print(f"Database: {database_path()}")
        if args.export:
            print(f"Exported CSVs to: {store.export(args.output)}")
        if args.summary:
            print("Local date   Sessions   Camera time   Upright time   Slouch time   Score    Coverage")
            for row in store.daily(args.limit):
                print(f"{row['local_date']} {row['session_count']:>8}   {time_label(row['elapsed_ms']):>11}   "
                      f"{time_label(row['upright_ms']):>12}   {time_label(row['slouch_ms']):>11}   "
                      f"{percent_label(row['score_pct']):>6}   {percent_label(row['coverage_pct']):>8}")
        elif not args.export:
            rows = store.recent_sessions(args.limit)
            if not rows:
                print("No sessions yet. Start and stop the camera in the app.")
            for row in rows:
                print(f"{row['started_at_utc']} | {row['status']} | {time_label(row['elapsed_ms'])} | "
                      f"score {percent_label(row['score_pct'])} | coverage {percent_label(row['coverage_pct'])} | "
                      f"alerts {row['alert_count']}")
        return 0
    except (OSError, sqlite3.Error, ValueError) as exc:
        print(f"History unavailable: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
