"""Small database helpers used by the agent."""
import os
from contextlib import contextmanager

import psycopg2
from dotenv import load_dotenv

load_dotenv()


@contextmanager
def cursor():
    """Open a connection, give a cursor, commit on success, roll back on error."""
    conn = psycopg2.connect(os.environ["DATABASE_URL"])
    try:
        with conn:
            with conn.cursor() as cur:
                yield cur
    finally:
        conn.close()


def get_or_create_user(telegram_id: int) -> int:
    with cursor() as cur:
        cur.execute(
            """INSERT INTO users (telegram_id) VALUES (%s)
               ON CONFLICT (telegram_id) DO UPDATE SET telegram_id = EXCLUDED.telegram_id
               RETURNING id""",
            (telegram_id,),
        )
        return cur.fetchone()[0]


def save_preference(user_id: int, kind: str, key: str, value: str) -> None:
    """Store one want or dealbreaker. Skips exact duplicates."""
    kind, key, value = kind.strip().lower(), key.strip().lower(), value.strip()
    with cursor() as cur:
        cur.execute(
            "SELECT 1 FROM preferences WHERE user_id=%s AND kind=%s AND key=%s AND lower(value)=lower(%s)",
            (user_id, kind, key, value),
        )
        if cur.fetchone():
            return
        cur.execute(
            "INSERT INTO preferences (user_id, kind, key, value) VALUES (%s, %s, %s, %s)",
            (user_id, kind, key, value),
        )


def get_preferences(user_id: int) -> list[dict]:
    with cursor() as cur:
        cur.execute("SELECT kind, key, value FROM preferences WHERE user_id=%s ORDER BY id", (user_id,))
        return [{"kind": k, "key": key, "value": v} for k, key, v in cur.fetchall()]


def save_feedback(user_id: int, job_id: int, rating: int) -> None:
    """rating: 1 = thumbs up, -1 = thumbs down. A user has one rating per job (the latest wins)."""
    with cursor() as cur:
        cur.execute("DELETE FROM feedback WHERE user_id=%s AND job_id=%s", (user_id, job_id))
        cur.execute(
            "INSERT INTO feedback (user_id, job_id, rating) VALUES (%s, %s, %s)", (user_id, job_id, rating)
        )


def get_disliked_job_ids(user_id: int) -> set[int]:
    with cursor() as cur:
        cur.execute("SELECT job_id FROM feedback WHERE user_id=%s AND rating=-1", (user_id,))
        return {r[0] for r in cur.fetchall()}
