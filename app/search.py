"""Job search over Postgres: keyword, semantic (pgvector) and hybrid (both, merged with RRF).

search_jobs() is what the agent calls as a tool. SEARCH_MODE in .env picks the default method
(hybrid unless you change it). The Phase 5 eval measured: hybrid >= semantic > keyword.
"""
import os
import re

import psycopg2
from dotenv import load_dotenv
from sentence_transformers import SentenceTransformer

from app.fusion import rrf, rrf_scores

load_dotenv()
MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
# Results less similar (in meaning) than this are dropped, so weak matches are not shown.
MIN_SCORE = float(os.getenv("MIN_SCORE", "0.35"))
SEARCH_MODE = os.getenv("SEARCH_MODE", "hybrid")
POOL = 30  # candidates taken from each method before merging
STOPWORDS = {"a", "an", "and", "the", "in", "for", "of", "to", "with", "job", "jobs", "role", "roles",
             "who", "i", "me", "my", "or"}
_model = None


def get_model():
    global _model
    if _model is None:
        _model = SentenceTransformer(MODEL_NAME)
    return _model


def to_pgvector(vec) -> str:
    return "[" + ",".join(f"{x:.6f}" for x in vec) + "]"


def _query_vector(query: str) -> str:
    return to_pgvector(get_model().encode(query, normalize_embeddings=True))


def _run(sql: str, params: tuple) -> list[tuple]:
    conn = psycopg2.connect(os.environ["DATABASE_URL"])
    try:
        with conn, conn.cursor() as cur:
            cur.execute(sql, params)
            return cur.fetchall()
    finally:
        conn.close()


def _job(id_, title, company, location, salary, description, score) -> dict:
    return {"id": id_, "title": title, "company": company, "location": location, "salary": salary,
            "score": round(float(score), 3), "description_snippet": (description or "")[:300]}


def semantic_search(query: str, limit: int = 10, min_score: float = 0.0, qvec: str | None = None) -> list[dict]:
    """Closest jobs by meaning. `score` is cosine similarity (1 = identical)."""
    qvec = qvec or _query_vector(query)
    rows = _run(
        """SELECT id, title, company, location, salary_text, description,
                  1 - (embedding <=> %s::vector) AS score
           FROM jobs WHERE embedding IS NOT NULL
           ORDER BY embedding <=> %s::vector LIMIT %s""",
        (qvec, qvec, limit),
    )
    return [_job(*r) for r in rows if r[6] >= min_score]


def keyword_search(query: str, limit: int = 10) -> list[dict]:
    """Postgres full-text search: matches words, not meaning. Any query word may match."""
    words = [w for w in re.findall(r"[a-z0-9]+", query.lower()) if len(w) > 1 and w not in STOPWORDS]
    if not words:
        return []
    tsq = " | ".join(words)
    doc = "to_tsvector('english', coalesce(title,'') || ' ' || coalesce(description,''))"
    rows = _run(
        f"""SELECT id, title, company, location, salary_text, description,
                   ts_rank({doc}, to_tsquery('english', %s)) AS r
            FROM jobs WHERE {doc} @@ to_tsquery('english', %s)
            ORDER BY r DESC LIMIT %s""",
        (tsq, tsq, limit),
    )
    return [_job(*r) for r in rows]


def _similarities(ids: list[int], qvec: str) -> dict[int, float]:
    if not ids:
        return {}
    rows = _run(
        "SELECT id, 1 - (embedding <=> %s::vector) FROM jobs WHERE id = ANY(%s) AND embedding IS NOT NULL",
        (qvec, ids),
    )
    return {r[0]: float(r[1]) for r in rows}


def hybrid_search(query: str, limit: int = 10, min_score: float = 0.0) -> list[dict]:
    """Semantic + keyword results merged with Reciprocal Rank Fusion.

    The order comes from the merge. `score` is the merged score scaled so the best job = 1.0.
    `similarity` is the job's meaning-similarity to the query; jobs below `min_score` are dropped.
    """
    qvec = _query_vector(query)
    sem = semantic_search(query, POOL, 0.0, qvec)
    kw = keyword_search(query, POOL)
    jobs = {j["id"]: j for j in kw}
    jobs.update({j["id"]: j for j in sem})
    scores = rrf_scores([[j["id"] for j in sem], [j["id"] for j in kw]])
    order = rrf([[j["id"] for j in sem], [j["id"] for j in kw]])
    sims = _similarities(order, qvec)
    best = scores[order[0]] if order else 1.0
    results = []
    for job_id in order:
        sim = sims.get(job_id, 0.0)
        if sim < min_score:
            continue
        job = dict(jobs[job_id])
        job["score"] = round(scores[job_id] / best, 3)
        job["similarity"] = round(sim, 3)
        results.append(job)
        if len(results) == limit:
            break
    return results


def search_jobs(query: str, limit: int = 5, min_score: float | None = None, mode: str | None = None) -> list[dict]:
    threshold = MIN_SCORE if min_score is None else min_score
    mode = mode or SEARCH_MODE
    if mode == "keyword":
        return keyword_search(query, limit)
    if mode == "semantic":
        return semantic_search(query, limit, threshold)
    return hybrid_search(query, limit, threshold)
