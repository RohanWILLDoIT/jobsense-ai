"""Score every method on the labeled queries.   Run:  python -m evals.run_eval [--show-misses]

Queries with no relevant job in the labels are left out (nothing to find).
Jobs nobody labeled count as not relevant, which is the standard pooled-judgment convention.
"""
import argparse
import json
import os
import sys
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from evals.methods import METHODS  # noqa: E402
from evals.metrics import hit_at_k, precision_at_k  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
K = 3


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--show-misses", action="store_true", help="list queries where a method found nothing relevant in its top 3")
    args = ap.parse_args()

    path = os.path.join(HERE, "labels.json")
    if not os.path.exists(path):
        print("No labels yet. Run: python -m evals.label")
        return 1
    labels = json.load(open(path))
    usable = {q: set(v["relevant"]) for q, v in labels.items() if v["relevant"]}
    skipped = len(labels) - len(usable)
    if not usable:
        print("No query has a relevant job labeled yet.")
        return 1

    results, misses = {}, {}
    for name, fn in METHODS.items():
        p_scores, h_scores, missed = [], [], []
        for q, rel in usable.items():
            ranked = [j["id"] for j in fn(q, 10)]
            p_scores.append(precision_at_k(ranked, rel, K))
            h = hit_at_k(ranked, rel, K)
            h_scores.append(h)
            if not h:
                missed.append(q)
        results[name] = {"precision_at_3": round(sum(p_scores) / len(p_scores), 3),
                         "hit_at_3": round(sum(h_scores) / len(h_scores), 3)}
        misses[name] = missed

    print(f"\nQueries scored: {len(usable)}  (left out, no relevant job: {skipped})\n")
    print(f"{'method':<10} {'precision@3':>12} {'hit@3':>8}")
    for name, r in results.items():
        print(f"{name:<10} {r['precision_at_3']:>12.3f} {r['hit_at_3']:>8.3f}")
    if args.show_misses:
        for name, missed in misses.items():
            print(f"\n{name}: no relevant job in top 3 for {len(missed)} queries")
            for q in missed:
                print("   -", q)

    out = {"date": str(date.today()), "queries_scored": len(usable), "results": results}
    with open(os.path.join(HERE, "results.json"), "w") as f:
        json.dump(out, f, indent=2)
    print("\nSaved to evals/results.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
