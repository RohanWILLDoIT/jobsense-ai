# JobSense AI

A conversational job-matching agent: tell it what you want in plain language, and it finds
matching jobs with semantic search and explains why each one fits you.

**Status:** Phase 1 (database + data loading). Built phase by phase; see the roadmap below.

## Roadmap
- [x] Phase 1: PostgreSQL + pgvector schema, jobs loader
- [ ] Phase 2: Embeddings and semantic search
- [ ] Phase 3: FastAPI + Telegram bot, structured JSON preferences, tool calls
- [ ] Phase 4: Memory, preference-based re-ranking, "why this job" reasons, feedback buttons
- [ ] Phase 5: Evals (precision@3)
- [ ] Phase 6: Docker deployment and a daily job refresh
- [ ] Phase 7: Real users and write-up

## Run Phase 1
```bash
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                                   # Windows: copy .env.example .env
docker compose up -d
python scripts/load_jobs.py --csv data/sample_jobs.csv
```
`data/sample_jobs.csv` is made-up test data. For real data, download a jobs CSV from Kaggle
into `data/jobs.csv` and run `python scripts/load_jobs.py --csv data/jobs.csv`.

Check the data:
```bash
docker exec -it jobsense-db psql -U jobsense -d jobsense -c "SELECT id, title, company, location FROM jobs LIMIT 5;"
```
