"""The retrieval methods being compared. Each takes (query, limit) and returns a ranked list of job dicts."""
import os
import re

import psycopg2
from dotenv import load_dotenv

from app.search import search_jobs
from evals.metrics import rrf

load_dotenv()
STOPWORDS = {"a", "an", "and", "the", "in", "for", "of", "to", "with", "job", "jobs", "role", "roles", "who", "i", "me", "my", "or"}


def keyword(query: str, limit: int = 10) -> list[dict]:
    """Baseline: classic Postgres full-text search (word match, no meaning). Any query word may match."""
    words = [w for w in re.findall(r"[a-z0-9]+", query.lower()) if len(w) > 1 and w not in STOPWORDS]
    if not words:
        return []
    tsq = " | ".join(words)
    doc = "to_tsvector('english', coalesce(title,'') || ' ' || coalesce(description,''))"
    sql = f"""SELECT id, title, company, location, left(description, 300), ts_rank({doc}, to_tsquery('english', %s)) AS r
              FROM jobs WHERE {doc} @@ to_tsquery('english', %s)
              ORDER BY r DESC LIMIT %s"""
    conn = psycopg2.connect(os.environ["DATABASE_URL"])
    try:
        with conn, conn.cursor() as cur:
            cur.execute(sql, (tsq, tsq, limit))
            rows = cur.fetchall()
    finally:
        conn.close()
    return [{"id": r[0], "title": r[1], "company": r[2], "location": r[3], "description_snippet": r[4]} for r in rows]


def semantic(query: str, limit: int = 10) -> list[dict]:
    """Embedding search (pgvector). min_score=0 so the eval measures pure ranking quality."""
    return search_jobs(query, limit, min_score=0.0)


def hybrid(query: str, limit: int = 10) -> list[dict]:
    """Semantic + keyword results merged with Reciprocal Rank Fusion."""
    sem, kw = semantic(query, 30), keyword(query, 30)
    by_id = {j["id"]: j for j in kw}
    by_id.update({j["id"]: j for j in sem})
    return [by_id[i] for i in rrf([[j["id"] for j in sem], [j["id"] for j in kw]])[:limit]]


METHODS = {"keyword": keyword, "semantic": semantic, "hybrid": hybrid}
