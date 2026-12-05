"""Turn every job's text into a 384-number vector (its "meaning") and store it in Postgres.

Usage:
    python scripts/embed_jobs.py
Safe to re-run: it only embeds jobs that don't have a vector yet.
"""
import os
import sys

from dotenv import load_dotenv
import psycopg2
from psycopg2.extras import execute_values
from sentence_transformers import SentenceTransformer

MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"  # produces 384-dimensional vectors
BATCH = 64


def to_pgvector(vec) -> str:
    """Postgres reads a vector from text like '[0.1,0.2,0.3]'."""
    return "[" + ",".join(f"{x:.6f}" for x in vec) + "]"


def job_text(title, company, location, description) -> str:
    # One string that captures everything search should "see" about the job.
    parts = [title, company, location, description]
    return ". ".join(p for p in parts if p)


def main() -> int:
    load_dotenv()
    url = os.getenv("DATABASE_URL")
    if not url:
        print("ERROR: DATABASE_URL is not set. Copy .env.example to .env first.")
        return 1

    print(f"Loading model {MODEL_NAME} (first run downloads about 90 MB)...")
    model = SentenceTransformer(MODEL_NAME)

    with psycopg2.connect(url) as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT id, title, company, location, description FROM jobs WHERE embedding IS NULL ORDER BY id"
        )
        rows = cur.fetchall()
        if not rows:
            print("Nothing to embed: every job already has a vector.")
        total = 0
        for i in range(0, len(rows), BATCH):
            chunk = rows[i : i + BATCH]
            texts = [job_text(*r[1:]) for r in chunk]
            vectors = model.encode(texts, normalize_embeddings=True)
            execute_values(
                cur,
                "UPDATE jobs SET embedding = data.emb::vector FROM (VALUES %s) AS data(id, emb) WHERE jobs.id = data.id",
                [(r[0], to_pgvector(v)) for r, v in zip(chunk, vectors)],
            )
            total += len(chunk)
            print(f"  embedded {total}/{len(rows)}")

        # An index makes similarity search fast when there are thousands of jobs.
        cur.execute(
            "CREATE INDEX IF NOT EXISTS idx_jobs_embedding ON jobs USING hnsw (embedding vector_cosine_ops)"
        )
    print("Done.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
