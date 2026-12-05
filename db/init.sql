-- Runs once, the first time the database volume is created.
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS jobs (
    id           BIGSERIAL PRIMARY KEY,
    external_id  TEXT UNIQUE NOT NULL,      -- hash of title|company|location, used to skip duplicates
    title        TEXT NOT NULL,
    company      TEXT,
    location     TEXT,
    salary_text  TEXT,                      -- raw salary string, parsed later if needed
    description  TEXT NOT NULL,
    url          TEXT,
    embedding    vector(384),               -- filled in Phase 2 (all-MiniLM-L6-v2 = 384 dims)
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS users (
    id           BIGSERIAL PRIMARY KEY,
    telegram_id  BIGINT UNIQUE NOT NULL,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- What a user wants, and what they refuse. Used to filter and re-rank (Phase 4).
CREATE TABLE IF NOT EXISTS preferences (
    id           BIGSERIAL PRIMARY KEY,
    user_id      BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    kind         TEXT NOT NULL CHECK (kind IN ('want', 'dealbreaker')),
    key          TEXT NOT NULL,             -- e.g. role, location, salary, industry
    value        TEXT NOT NULL,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_preferences_user ON preferences(user_id);

-- Thumbs up / down on a recommended job (Phase 4, used by evals in Phase 5).
CREATE TABLE IF NOT EXISTS feedback (
    id           BIGSERIAL PRIMARY KEY,
    user_id      BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    job_id       BIGINT NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
    rating       SMALLINT NOT NULL CHECK (rating IN (-1, 1)),
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_feedback_job ON feedback(job_id);
