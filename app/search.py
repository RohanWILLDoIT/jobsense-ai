"""Semantic job search over the pgvector column. Used by the CLI script and by the agent as a tool."""
import os

import psycopg2
from dotenv import load_dotenv
from sentence_transformers import SentenceTransformer

load_dotenv()
MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
# Results less similar than this are dropped, so weak matches (like the sales job for an LLM
# query in Phase 2) don't get shown. Tune it with the Phase 5 eval.
MIN_SCORE = float(os.getenv("MIN_SCORE", "0.35"))
_model = None


def get_model():
    global _model
    if _model is None:
        _model = SentenceTransformer(MODEL_NAME)
    return _model


def to_pgvector(vec) -> str:
    return "[" + ",".join(f"{x:.6f}" for x in vec) + "]"


def search_jobs(query: str, limit: int = 5, min_score: float | None = None) -> list[dict]:
    threshold = MIN_SCORE if min_score is None else min_score
    qvec = to_pgvector(get_model().encode(query, normalize_embeddings=True))
    conn = psycopg2.connect(os.environ["DATABASE_URL"])
    try:
        with conn, conn.cursor() as cur:
            cur.execute(
                """SELECT id, title, company, location, salary_text, description,
                          1 - (embedding <=> %s::vector) AS score
                   FROM jobs WHERE embedding IS NOT NULL
                   ORDER BY embedding <=> %s::vector LIMIT %s""",
                (qvec, qvec, limit),
            )
            rows = cur.fetchall()
    finally:
        conn.close()
    results = []
    for id_, title, company, location, salary, description, score in rows:
        if score < threshold:
            continue
        results.append({
            "id": id_, "title": title, "company": company, "location": location,
            "salary": salary, "score": round(float(score), 3),
            "description_snippet": (description or "")[:300],
        })
    return results
