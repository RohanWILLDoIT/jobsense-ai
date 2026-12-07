# JobSense AI

A conversational job-matching agent: tell it what you want in plain language, and it finds
matching jobs with hybrid search (semantic + keyword) and explains why each one fits you.

**Status:** Phase 6 (Docker).

## Roadmap
- [x] Phase 1: PostgreSQL + pgvector schema, jobs loader
- [x] Phase 2: Embeddings and semantic search
- [x] Phase 3: LLM agent with tool calls (`search_jobs`, `save_preference`), FastAPI backend, Telegram bot
- [x] Phase 4: Preference-based re-ranking, 👍/👎 feedback buttons
- [x] Phase 5: Evals (precision@3), hybrid search
- [x] Phase 6: Docker Compose (db, api, bot, daily refresh)
- [ ] Phase 7: Real users and write-up

## How it works
```
Telegram message -> agent (Groq LLM) -> tool calls -> Postgres + pgvector
                         |-- save_preference(kind, key, value)   structured preferences
                         |-- search_jobs(query, limit)           hybrid search (RRF of semantic + keyword)
                                  -> re-rank: drop dealbreakers and disliked jobs, boost matched wants
Reply with 👍/👎 buttons -> feedback table -> disliked jobs are never shown to that user again
```

## Evaluation
20 hand-labeled queries (`evals/labels.json`), `python -m evals.run_eval`:

| method | precision@3 | hit@3 |
|---|---|---|
| keyword (baseline) | 0.467 | 0.750 |
| semantic | 0.633 | 0.900 |
| hybrid | 0.650 | 0.950 |

Hybrid vs semantic is within noise at this sample size; both clearly beat keyword. Judgments are pooled
from keyword and semantic results and use a strict "must be visible in the job text" rule.

## Run with Docker
```bash
cp .env.example .env        # fill GROQ_API_KEY, TELEGRAM_BOT_TOKEN (and GROQ_MODEL if needed)
docker compose up -d --build
docker compose logs -f bot  # watch the bot
```
Services: `db` (Postgres + pgvector), `api` (FastAPI on :8000, docs at /docs), `bot` (Telegram),
`refresh` (daily: loads new CSVs from `data/incoming/`, embeds new jobs).

First-time data load (from your machine, with the virtualenv):
```bash
python scripts/load_jobs.py --csv data/jobs.csv --limit 5000 && python scripts/embed_jobs.py
```

## Run without Docker
```bash
python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt
python -m app.bot
```
