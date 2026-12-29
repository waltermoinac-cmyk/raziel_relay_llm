"""Export the anonymous answer log as CSV, newest first.

Usage (on the server, from the project folder):
    venv/bin/python -m scripts.export_answers > answers.csv
    venv/bin/python -m scripts.export_answers --limit 20
    venv/bin/python -m scripts.export_answers --db /path/to/answers.db
"""
import argparse
import csv
import sys
from pathlib import Path

from core.answer_log import COLUMNS, AnswerLog

DEFAULT_DB = Path(__file__).resolve().parent.parent / "data" / "answers.db"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--db", default=str(DEFAULT_DB), help="SQLite file (default: data/answers.db)")
    parser.add_argument("--limit", type=int, default=None, help="Only the newest N rows")
    args = parser.parse_args(argv)
    if not Path(args.db).exists():
        print(f"No answer log at {args.db}", file=sys.stderr)
        return 1
    # Read only; a long retention is irrelevant here, so pass a large value.
    log = AnswerLog(args.db, retention_days=36500)
    writer = csv.DictWriter(sys.stdout, fieldnames=COLUMNS)
    writer.writeheader()
    for row in log.rows(limit=args.limit):
        writer.writerow(row)
    return 0


if __name__ == "__main__":
    sys.exit(main())
