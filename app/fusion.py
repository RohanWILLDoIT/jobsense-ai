"""Reciprocal Rank Fusion. Pure Python (no database, no model), so it is easy to test."""


def rrf_scores(rank_lists: list[list[int]], k: int = 60) -> dict[int, float]:
    """Each list is a ranking of job ids, best first. A job near the top of any list scores high;
    appearing in several lists adds up."""
    scores: dict[int, float] = {}
    for ranking in rank_lists:
        for pos, job_id in enumerate(ranking, start=1):
            scores[job_id] = scores.get(job_id, 0.0) + 1.0 / (k + pos)
    return scores


def rrf(rank_lists: list[list[int]], k: int = 60) -> list[int]:
    """The merged ranking: job ids, best first."""
    scores = rrf_scores(rank_lists, k)
    return sorted(scores, key=lambda j: scores[j], reverse=True)
