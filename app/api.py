"""FastAPI backend.   Run:  uvicorn app.api:app --reload      Docs: http://127.0.0.1:8000/docs"""
from fastapi import FastAPI, Query
from pydantic import BaseModel

from app.agent import chat
from app.search import search_jobs

app = FastAPI(title="JobSense AI")


class ChatIn(BaseModel):
    telegram_id: int
    message: str


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/search")
def search(q: str = Query(..., min_length=1), limit: int = Query(5, ge=1, le=20)):
    return {"results": search_jobs(q, limit)}


@app.post("/chat")
def chat_endpoint(body: ChatIn):
    return {"reply": chat(body.telegram_id, body.message)}
