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
