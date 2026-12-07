"""Add new jobs and embed them. Runs once a day inside the `refresh` container.

How it works: drop new job CSV files (same format as the original dataset) into data/incoming/.
This script loads them (duplicates are skipped), embeds every job that has no vector yet, and moves
each processed file to data/processed/. If data/incoming/ is empty, it only embeds anything missing.

Usage:
    python scripts/refresh_jobs.py
    python scripts/refresh_jobs.py --dry-run     # parse the files and report; touch nothing
"""
import argparse
import glob
import os
import sys

import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from scripts.load_jobs import build_rows, find_columns  # noqa: E402

INCOMING = os.path.join(ROOT, "data", "incoming")
PROCESSED = os.path.join(ROOT, "data", "processed")


def load_file(path: str, dry_run: bool) -> int:
    df = pd.read_csv(path, dtype=str, on_bad_lines="skip")
    mapping = find_columns(df)
    if "title" not in mapping or "description" not in mapping:
        print(f"  skipped {os.path.basename(path)}: no title/description column found")
        return 0
    rows = build_rows(df, mapping)
    if dry_run:
        print(f"  {os.path.basename(path)}: {len(rows)} usable rows (dry run)")
        return 0

    import psycopg2
    from psycopg2.extras import execute_values

    conn = psycopg2.connect(os.environ["DATABASE_URL"])
    try:
        with conn, conn.cursor() as cur:
            cur.execute("SELECT count(*) FROM jobs")
            before = cur.fetchone()[0]
            execute_values(
                cur,
                """INSERT INTO jobs (external_id, title, company, location, salary_text, description, url)
                   VALUES %s ON CONFLICT (external_id) DO NOTHING""",
                rows,
                page_size=1000,
            )
            cur.execute("SELECT count(*) FROM jobs")
            added = cur.fetchone()[0] - before
    finally:
        conn.close()
    print(f"  {os.path.basename(path)}: {added} new jobs added")
    return added


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    os.makedirs(INCOMING, exist_ok=True)
    os.makedirs(PROCESSED, exist_ok=True)
    files = sorted(glob.glob(os.path.join(INCOMING, "*.csv")))
    print(f"Refresh: {len(files)} file(s) in data/incoming/")
    for path in files:
        load_file(path, args.dry_run)
        if not args.dry_run:
            os.replace(path, os.path.join(PROCESSED, os.path.basename(path)))
    if args.dry_run:
        return 0

    from scripts.embed_jobs import main as embed_main
    return embed_main()


if __name__ == "__main__":
    sys.exit(main())
