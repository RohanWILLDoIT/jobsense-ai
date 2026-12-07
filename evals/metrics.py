"""Ranking metrics. Pure Python, so they are easy to test."""
from app.fusion import rrf  # noqa: F401  (re-exported; tests import it from here)


def precision_at_k(ranked_ids: list[int], relevant: set[int], k: int = 3) -> float:
    """Of the top k slots, what fraction hold a relevant job? (Fixed denominator k.)"""
    return sum(1 for i in ranked_ids[:k] if i in relevant) / k


def hit_at_k(ranked_ids: list[int], relevant: set[int], k: int = 3) -> float:
    """1.0 if at least one relevant job is in the top k, else 0.0."""
    return 1.0 if any(i in relevant for i in ranked_ids[:k]) else 0.0
