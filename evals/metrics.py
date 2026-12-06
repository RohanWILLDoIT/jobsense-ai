"""Ranking metrics. Pure Python, so they are easy to test."""


def precision_at_k(ranked_ids: list[int], relevant: set[int], k: int = 3) -> float:
    """Of the top k slots, what fraction hold a relevant job? (Fixed denominator k.)"""
    return sum(1 for i in ranked_ids[:k] if i in relevant) / k


def hit_at_k(ranked_ids: list[int], relevant: set[int], k: int = 3) -> float:
    """1.0 if at least one relevant job is in the top k, else 0.0."""
    return 1.0 if any(i in relevant for i in ranked_ids[:k]) else 0.0


def rrf(rank_lists: list[list[int]], k: int = 60) -> list[int]:
    """Reciprocal Rank Fusion: merge several ranked id lists into one.
    A job near the top of any list gets a high score; appearing in several lists adds up."""
    scores: dict[int, float] = {}
    for ranking in rank_lists:
        for pos, job_id in enumerate(ranking, start=1):
            scores[job_id] = scores.get(job_id, 0.0) + 1.0 / (k + pos)
    return sorted(scores, key=lambda j: scores[j], reverse=True)
