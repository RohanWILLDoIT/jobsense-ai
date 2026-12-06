"""Run:  python -m tests.test_ranking     (or: pytest)"""
from app.ranking import rerank

JOBS = [
    {"id": 1, "title": "Backend Engineer (Python)", "company": "Finlytics", "location": "Pune, India", "score": 0.55},
    {"id": 2, "title": "Sales Development Representative", "company": "CloudReach", "location": "Mumbai, India", "score": 0.58},
    {"id": 3, "title": "Data Analyst", "company": "RetailNest", "location": "Pune, India",
     "description": "Analyze sales data with SQL", "score": 0.50},
    {"id": 4, "title": "NLP Engineer", "company": "Vaani Labs", "location": "Remote, India", "score": 0.52},
]


def ids(result):
    return [j["id"] for j in result]


def test_dealbreaker_removes_job():
    prefs = [{"kind": "dealbreaker", "key": "role", "value": "sales roles"}]
    assert 2 not in ids(rerank(JOBS, prefs))


def test_dealbreaker_does_not_match_description_words():
    # "sales" appears in job 3's description, but the role dealbreaker only checks titles.
    prefs = [{"kind": "dealbreaker", "key": "role", "value": "sales"}]
    assert 3 in ids(rerank(JOBS, prefs))


def test_want_boosts_matching_location():
    prefs = [{"kind": "want", "key": "location", "value": "Pune"}]
    out = rerank(JOBS, prefs)
    assert out[0]["id"] == 2 or out[0]["id"] == 1
    pune = next(j for j in out if j["id"] == 3)
    assert pune["rank_score"] == 0.55 and pune["matched_preferences"] == ["location: Pune"]


def test_want_can_change_order():
    prefs = [{"kind": "want", "key": "location", "value": "Pune"}]
    out = rerank([j for j in JOBS if j["id"] in (1, 4)], prefs)
    assert ids(out) == [1, 4]   # job 1 (0.55 + 0.05) beats job 4 (0.52)


def test_remote_want():
    prefs = [{"kind": "want", "key": "remote", "value": "yes"}]
    out = rerank(JOBS, prefs)
    assert next(j for j in out if j["id"] == 4)["rank_score"] == 0.57


def test_disliked_job_is_removed():
    assert 1 not in ids(rerank(JOBS, [], {1}))


def test_boost_is_capped():
    prefs = [{"kind": "want", "key": "role", "value": "python"}, {"kind": "want", "key": "location", "value": "pune"},
             {"kind": "want", "key": "company", "value": "finlytics"}, {"kind": "want", "key": "role", "value": "backend"}]
    job = next(j for j in rerank(JOBS, prefs) if j["id"] == 1)
    assert job["rank_score"] == round(0.55 + 0.15, 3)


if __name__ == "__main__":
    tests = [v for k, v in dict(globals()).items() if k.startswith("test_")]
    for t in tests:
        t()
        print("ok", t.__name__)
    print(f"{len(tests)} tests passed")
