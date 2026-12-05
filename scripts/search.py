"""Semantic job search.

Usage:
    python scripts/search.py "python backend job in Pune"
    python scripts/search.py "internship working with LLMs" --limit 3

`search_jobs()` is also what the AI agent will call as a tool in Phase 3.
"""
import argparse
import os
import sys

from dotenv import load_dotenv
import psycopg2
from sentence_transformers import SentenceTransformer

MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
_model = None


def _get_model():
    global _model
    if _model is None:
        _model = SentenceTransformer(MODEL_NAME)
    return _model


def to_pgvector(vec) -> str:
    return "[" + ",".join(f"{x:.6f}" for x in vec) + "]"


def search_jobs(query: str, limit: int = 5) -> list[dict]:
    """Return the jobs whose meaning is closest to the query."""
    load_dotenv()
    qvec = to_pgvector(_get_model().encode(query, normalize_embeddings=True))
    with psycopg2.connect(os.environ["DATABASE_URL"]) as conn, conn.cursor() as cur:
        # <=> is pgvector's cosine distance (0 = identical). 1 - distance = similarity.
        cur.execute(
            """SELECT id, title, company, location, salary_text, 1 - (embedding <=> %s::vector) AS score
               FROM jobs WHERE embedding IS NOT NULL
               ORDER BY embedding <=> %s::vector LIMIT %s""",
            (qvec, qvec, limit),
        )
        cols = ["id", "title", "company", "location", "salary_text", "score"]
        return [dict(zip(cols, r)) for r in cur.fetchall()]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("query")
    ap.add_argument("--limit", type=int, default=5)
    args = ap.parse_args()
    results = search_jobs(args.query, args.limit)
    if not results:
        print("No results. Did you run scripts/embed_jobs.py?")
        return 1
    for i, j in enumerate(results, 1):
        print(f"{i}. {j['title']} | {j['company']} | {j['location']} | {j['salary_text']}  (score {j['score']:.2f})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
