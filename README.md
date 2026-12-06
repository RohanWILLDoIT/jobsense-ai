# JobSense AI

A conversational job-matching agent: tell it what you want in plain language, and it finds
matching jobs with semantic search and explains why each one fits you.

**Status:** Phase 3 (agent + API + Telegram bot).

## Roadmap
- [x] Phase 1: PostgreSQL + pgvector schema, jobs loader
- [x] Phase 2: Embeddings and semantic search
- [x] Phase 3: LLM agent with tool calls (`search_jobs`, `save_preference`), FastAPI backend, Telegram bot
- [ ] Phase 4: Preference-based re-ranking, feedback buttons
- [ ] Phase 5: Evals (precision@3)
- [ ] Phase 6: Docker deployment and a daily job refresh
- [ ] Phase 7: Real users and write-up

## How it works
```
Telegram message -> agent (Groq LLM) -> tool calls -> Postgres + pgvector -> reply
                         |-- save_preference(kind, key, value)   structured preferences
                         |-- search_jobs(query, limit)           semantic search
```

## Setup
```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # then fill GROQ_API_KEY and TELEGRAM_BOT_TOKEN
docker compose up -d
python scripts/load_jobs.py --csv data/sample_jobs.csv
python scripts/embed_jobs.py
```

## Run
```bash
python -m app.agent "I want a python backend job in Pune, no sales roles"   # test the agent
uvicorn app.api:app --reload                                                 # API docs at /docs
python -m app.bot                                                            # Telegram bot
```
