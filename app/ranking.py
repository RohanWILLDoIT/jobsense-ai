"""Preference-based re-ranking. Pure Python (no database, no LLM), so it is easy to test.

Input : jobs from semantic search (each has a similarity `score`), the user's saved preferences,
        and the ids of jobs the user has already thumbs-downed.
Output: jobs sorted best-first, with
          - jobs that break a dealbreaker removed,
          - jobs the user disliked removed,
          - a small boost for each "want" the job satisfies (capped),
          - `matched_preferences` listing why a job got boosted (so the LLM can explain it truthfully).
"""

BOOST_PER_WANT = 0.05
MAX_BOOST = 0.15
IGNORED_WORDS = {"role", "roles", "job", "jobs", "position", "positions", "work", "the", "and", "any", "in"}

# Which job fields a preference key is checked against. Unknown keys default to the title only,
# because matching the long description causes false hits (e.g. "sales" inside "analyze sales data").
KEY_FIELDS = {
    "role": ["title"], "title": ["title"], "job": ["title"], "skill": ["title"],
    "location": ["location"], "city": ["location"], "remote": ["location"],
    "company": ["company"], "industry": ["title", "company"],
}


def _tokens(value: str) -> list[str]:
    words = "".join(c.lower() if c.isalnum() else " " for c in value or "").split()
    return [w for w in words if len(w) > 2 and w not in IGNORED_WORDS]


def _matches(pref: dict, job: dict) -> bool:
    key = (pref.get("key") or "").lower()
    value = (pref.get("value") or "").lower()
    if key == "salary":
        return False  # salary text is free-form ("INR 12-18 LPA"); not compared here
    if key == "remote":
        negative = value in {"no", "false", "none", "not remote"}
        return (not negative) and "remote" in (job.get("location") or "").lower()
    fields = KEY_FIELDS.get(key, ["title"])
    haystack = " ".join((job.get(f) or "") for f in fields).lower()
    tokens = _tokens(value)
    return bool(tokens) and any(t in haystack for t in tokens)


def rerank(jobs: list[dict], prefs: list[dict], disliked_ids: set[int] | None = None) -> list[dict]:
    disliked_ids = disliked_ids or set()
    wants = [p for p in prefs if p.get("kind") == "want"]
    dealbreakers = [p for p in prefs if p.get("kind") == "dealbreaker"]
    ranked = []
    for job in jobs:
        if job.get("id") in disliked_ids:
            continue
        if any(_matches(d, job) for d in dealbreakers):
            continue
        matched = [p for p in wants if _matches(p, job)]
        boost = min(BOOST_PER_WANT * len(matched), MAX_BOOST)
        out = dict(job)
        out["rank_score"] = round(job.get("score", 0.0) + boost, 3)
        out["matched_preferences"] = [f"{p['key']}: {p['value']}" for p in matched]
        ranked.append(out)
    ranked.sort(key=lambda j: j["rank_score"], reverse=True)
    return ranked
