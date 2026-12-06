# JobSense AI

A conversational job-matching agent: tell it what you want in plain language, and it finds
matching jobs with semantic search and explains why each one fits you.

**Status:** Phase 4 (re-ranking + feedback).

## Roadmap
- [x] Phase 1: PostgreSQL + pgvector schema, jobs loader
- [x] Phase 2: Embeddings and semantic search
- [x] Phase 3: LLM agent with tool calls (`search_jobs`, `save_preference`), FastAPI backend, Telegram bot
- [x] Phase 4: Preference-based re-ranking, 👍/👎 feedback buttons
- [ ] Phase 5: Evals (precision@3)
- [ ] Phase 6: Docker deployment and a daily job refresh
- [ ] Phase 7: Real users and write-up

## How it works
```
Telegram message -> agent (Groq LLM) -> tool calls -> Postgres + pgvector
                         |-- save_preference(kind, key, value)   structured preferences
                         |-- search_jobs(query, limit)           semantic search
                                  -> re-rank: drop dealbreakers and disliked jobs, boost matched wants
Reply with 👍/👎 buttons -> feedback table -> disliked jobs are never shown to that user again
```

## Setup
```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # then fill GROQ_API_KEY and TELEGRAM_BOT_TOKEN (and GROQ_MODEL if needed)
docker compose up -d
python scripts/load_jobs.py --csv data/sample_jobs.csv
python scripts/embed_jobs.py
```

## Run
```bash
python -m app.agent "I want a python backend job in Pune, no sales roles"   # test the agent
uvicorn app.api:app --reload                                                 # API docs at /docs
python -m app.bot                                                            # Telegram bot
python -m tests.test_ranking                                                 # unit tests
```
