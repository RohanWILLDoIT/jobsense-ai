"""The retrieval methods being compared. Each takes (query, limit) and returns a ranked list of job dicts.
They call the same functions the app uses, so the eval measures what the bot really runs."""
from app.search import hybrid_search, keyword_search, semantic_search


def keyword(query: str, limit: int = 10) -> list[dict]:
    return keyword_search(query, limit)


def semantic(query: str, limit: int = 10) -> list[dict]:
    return semantic_search(query, limit, min_score=0.0)   # no threshold: measure pure ranking quality


def hybrid(query: str, limit: int = 10) -> list[dict]:
    return hybrid_search(query, limit, min_score=0.0)


METHODS = {"keyword": keyword, "semantic": semantic, "hybrid": hybrid}
