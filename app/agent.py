"""The JobSense agent: an LLM that can call two tools.

  save_preference(kind, key, value)  -> stores a want / dealbreaker as structured data in Postgres
  search_jobs(query, limit)          -> semantic search over the jobs table

Flow for one message: load saved preferences -> ask the LLM -> if it asks for tools, run them and
send the results back -> repeat until it writes a final answer.

Test without Telegram:  python -m app.agent "I want a python backend job in Pune, no sales roles"
"""
import argparse
import json
import logging
import os

from dotenv import load_dotenv
from groq import Groq

from app import db
from app.ranking import rerank
from app.search import search_jobs

load_dotenv()
log = logging.getLogger("jobsense.agent")

MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
CANDIDATES = 15       # how many search hits to fetch before re-ranking
MAX_STEPS = 5          # safety limit on tool-calling rounds
HISTORY_TURNS = 6      # recent messages remembered per user (in memory)
_client = None
HISTORY: dict[int, list[dict]] = {}

SYSTEM_PROMPT = """You are JobSense, a job-search assistant chatting with a user on Telegram.

Rules:
- Only recommend jobs returned by the search_jobs tool. Never invent jobs, companies or salaries.
- When the user states something they want (role, location, salary, remote, industry) or refuse, call
  save_preference once per item. Use kind "want" or "dealbreaker".
- To find jobs, call search_jobs with a short natural-language query that combines the request with the
  user's saved wants. Results are already filtered for dealbreakers and ranked for this user: keep the order.
- When a job has matched_preferences, mention them in your one-sentence reason. Never claim a match that
  is not in the tool result.
- If search_jobs returns nothing, say so and suggest how to rephrase.
- Show at most 3 jobs. For each: title, company, location, salary if known, and one sentence on why it fits.
- Plain text only (no markdown). Keep it brief."""

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "search_jobs",
            "description": "Semantic search over job postings. Returns the closest matches.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Natural-language description of the wanted job"},
                    "limit": {"type": "integer", "description": "How many results (1-5)"},
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "save_preference",
            "description": "Remember something the user wants or refuses, for future searches.",
            "parameters": {
                "type": "object",
                "properties": {
                    "kind": {"type": "string", "enum": ["want", "dealbreaker"]},
                    "key": {"type": "string", "description": "role, location, salary, industry, remote or other"},
                    "value": {"type": "string"},
                },
                "required": ["kind", "key", "value"],
            },
        },
    },
]


def _get_client() -> Groq:
    global _client
    if _client is None:
        _client = Groq(api_key=os.environ["GROQ_API_KEY"])
    return _client


def run_tool(name: str, args: dict, user_id: int) -> dict:
    if name == "search_jobs":
        limit = max(1, min(int(args.get("limit", 5)), 5))
        pool = search_jobs(str(args["query"]), CANDIDATES)
        jobs = rerank(pool, db.get_preferences(user_id), db.get_disliked_job_ids(user_id))[:limit]
        return {"jobs": jobs} if jobs else {"jobs": [], "note": "no close matches"}
    if name == "save_preference":
        kind = str(args.get("kind", "")).lower()
        if kind not in ("want", "dealbreaker"):
            return {"error": "kind must be 'want' or 'dealbreaker'"}
        db.save_preference(user_id, kind, str(args["key"]), str(args["value"]))
        return {"saved": True}
    return {"error": f"unknown tool {name}"}


def _preferences_text(prefs: list[dict]) -> str:
    if not prefs:
        return "Saved preferences for this user: none yet."
    lines = [f"- {p['kind']} | {p['key']}: {p['value']}" for p in prefs]
    return "Saved preferences for this user:\n" + "\n".join(lines)


def _remember(telegram_id: int, message: str, reply: str) -> None:
    hist = HISTORY.setdefault(telegram_id, [])
    hist += [{"role": "user", "content": message}, {"role": "assistant", "content": reply}]
    HISTORY[telegram_id] = hist[-HISTORY_TURNS:]


def chat_with_jobs(telegram_id: int, message: str) -> tuple[str, list[dict]]:
    """Returns (reply text, jobs the reply actually mentions) so the bot can attach feedback buttons."""
    candidates: list[dict] = []
    try:
        user_id = db.get_or_create_user(telegram_id)
        system = SYSTEM_PROMPT + "\n\n" + _preferences_text(db.get_preferences(user_id))
        messages = [{"role": "system", "content": system}]
        messages += HISTORY.get(telegram_id, [])
        messages.append({"role": "user", "content": message})

        for step in range(MAX_STEPS):
            resp = _get_client().chat.completions.create(
                model=MODEL, messages=messages, tools=TOOLS, tool_choice="auto", temperature=0.2
            )
            msg = resp.choices[0].message
            if not msg.tool_calls:
                reply = msg.content or "Sorry, I have nothing to say to that."
                _remember(telegram_id, message, reply)
                return reply, _jobs_in_reply(reply, candidates)

            messages.append({
                "role": "assistant",
                "content": msg.content or "",
                "tool_calls": [
                    {"id": tc.id, "type": "function",
                     "function": {"name": tc.function.name, "arguments": tc.function.arguments}}
                    for tc in msg.tool_calls
                ],
            })
            for tc in msg.tool_calls:
                try:
                    args = json.loads(tc.function.arguments or "{}")
                    result = run_tool(tc.function.name, args, user_id)
                except Exception as exc:  # a failed tool is reported back to the LLM, not fatal
                    log.exception("tool %s failed", tc.function.name)
                    result = {"error": str(exc)}
                log.info("step %d: %s(%s) -> %s", step + 1, tc.function.name, tc.function.arguments,
                         json.dumps(result)[:300])
                if tc.function.name == "search_jobs":
                    candidates += result.get("jobs", [])
                messages.append({"role": "tool", "tool_call_id": tc.id, "content": json.dumps(result)})

        # The model kept calling tools. Make it answer from what it already has.
        log.warning("hit MAX_STEPS without a final answer; forcing one")
        messages.append({"role": "user", "content": "Stop calling tools. Answer now using the tool results above."})
        try:
            final = _get_client().chat.completions.create(model=MODEL, messages=messages, temperature=0.2)
            reply = final.choices[0].message.content
        except Exception:
            log.exception("forced final answer failed")
            reply = None
        if reply:
            _remember(telegram_id, message, reply)
            return reply, _jobs_in_reply(reply, candidates)
        return "Sorry, I couldn't finish that. Could you rephrase?", []
    except Exception:
        log.exception("chat failed")
        return "Something went wrong on my side. Please try again in a moment.", []


def _jobs_in_reply(reply: str, candidates: list[dict], cap: int = 3) -> list[dict]:
    """Jobs from this turn's search results whose title appears in the reply (max 3, no repeats)."""
    seen, shown = set(), []
    for job in candidates:
        if job["id"] not in seen and job["title"].lower() in reply.lower():
            seen.add(job["id"])
            shown.append(job)
    return shown[:cap]


def chat(telegram_id: int, message: str) -> str:
    return chat_with_jobs(telegram_id, message)[0]


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    ap = argparse.ArgumentParser()
    ap.add_argument("message")
    ap.add_argument("--user", type=int, default=1, help="fake telegram id for testing")
    a = ap.parse_args()
    print(chat(a.user, a.message))
