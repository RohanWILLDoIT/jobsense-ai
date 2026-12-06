"""Load a jobs CSV into the `jobs` table.

Usage:
    python scripts/load_jobs.py --csv data/sample_jobs.csv
    python scripts/load_jobs.py --csv data/jobs.csv --limit 5000
    python scripts/load_jobs.py --csv data/jobs.csv --dry-run     # no database needed
"""
import argparse
import hashlib
import os
import sys

import pandas as pd

# Different Kaggle datasets name their columns differently. We look for any of these (case-insensitive).
ALIASES = {
    "title": ["title", "job_title", "job title", "job name", "jobname", "position", "jobtitle"],
    "company": ["company", "company_name", "company name", "employer", "organization"],
    "location": ["location", "job_location", "job location", "city", "place"],
    "salary_text": ["salary", "salary_range", "salary range", "salary_text", "pay", "ctc"],
    "description": ["description", "job_description", "job description", "jobdescription", "jd", "summary", "details"],
    "skills": ["skills", "key_skills", "key skills", "skill"],
    "experience": ["yoe", "experience", "years of experience", "exp"],
    "url": ["url", "link", "job_url", "job_link", "apply_link", "website"],
}


def find_columns(df: pd.DataFrame) -> dict:
    lower = {c.lower().strip().rstrip(":").strip(): c for c in df.columns}  # "Industry:" -> "industry"
    mapping = {}
    for field, names in ALIASES.items():
        for n in names:
            if n in lower:
                mapping[field] = lower[n]
                break
    return mapping


def clean(value) -> str | None:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    text = " ".join(str(value).split())
    return text or None


def make_external_id(title: str, company: str | None, location: str | None) -> str:
    key = "|".join([title.lower(), (company or "").lower(), (location or "").lower()])
    return hashlib.sha1(key.encode("utf-8")).hexdigest()


def build_rows(df: pd.DataFrame, mapping: dict) -> list[tuple]:
    rows, seen = [], set()
    for _, r in df.iterrows():
        get = lambda f: clean(r[mapping[f]]) if f in mapping else None
        title, description = get("title"), get("description")
        if not title or not description:
            continue  # a job without a title or description is useless for search
        # Skills and experience make the text richer for semantic search.
        if get("skills"):
            description += f" Skills: {get('skills')}."
        if get("experience"):
            description += f" Experience: {get('experience')}."
        company, location = get("company"), get("location")
        ext = make_external_id(title, company, location)
        if ext in seen:
            continue
        seen.add(ext)
        rows.append((ext, title, company, location, get("salary_text"), description, get("url")))
    return rows


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", required=True)
    ap.add_argument("--limit", type=int, default=None, help="load only the first N rows")
    ap.add_argument("--dry-run", action="store_true", help="parse and report, do not touch the database")
    args = ap.parse_args()

    df = pd.read_csv(args.csv, dtype=str, on_bad_lines="skip")
    if args.limit:
        df = df.head(args.limit)

    mapping = find_columns(df)
    print("Columns in CSV:", list(df.columns))
    print("Detected mapping:", mapping)
    missing = [f for f in ("title", "description") if f not in mapping]
    if missing:
        print(f"\nERROR: could not find a column for {missing}. Add its name to ALIASES in this script.")
        return 1

    rows = build_rows(df, mapping)
    print(f"{len(rows)} usable rows out of {len(df)}")
    if args.dry_run:
        for row in rows[:3]:
            print("  e.g.", row[1], "|", row[2], "|", row[3])
        return 0

    import psycopg2
    from dotenv import load_dotenv
    from psycopg2.extras import execute_values

    load_dotenv()
    url = os.getenv("DATABASE_URL")
    if not url:
        print("ERROR: DATABASE_URL is not set. Copy .env.example to .env first.")
        return 1

    with psycopg2.connect(url) as conn, conn.cursor() as cur:
        before = None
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
        after = cur.fetchone()[0]
    print(f"Inserted {after - before} new jobs. Table now has {after} jobs.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
