"""Command-line search.   python scripts/search.py "python backend job in Pune" [--mode keyword|semantic|hybrid]"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app.search import search_jobs  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("query")
    ap.add_argument("--limit", type=int, default=5)
    ap.add_argument("--mode", choices=["keyword", "semantic", "hybrid"], default=None)
    ap.add_argument("--min-score", type=float, default=None, help="override MIN_SCORE")
    args = ap.parse_args()
    results = search_jobs(args.query, args.limit, args.min_score, args.mode)
    if not results:
        print("No close matches.")
        return 0
    for i, j in enumerate(results, 1):
        print(f"{i}. {j['title']} | {j['company']} | {j['location']} | {j['salary']}  (score {j['score']:.2f})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
