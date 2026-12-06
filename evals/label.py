"""Label which jobs are relevant for each test query.   Run:  python -m evals.label

For every query it shows a pool of candidate jobs (top results from keyword AND semantic search,
shuffled so ranking order doesn't bias you) and you type which ones are relevant.
Progress is saved after every query to evals/labels.json, so you can stop and continue later.

What counts as relevant: a job someone who typed that query would reasonably want to apply to.
"""
import json
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from evals.methods import keyword, semantic  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
QUERIES = os.path.join(HERE, "queries.txt")
LABELS = os.path.join(HERE, "labels.json")
POOL = 8  # candidates taken from each method


def load_labels() -> dict:
    if os.path.exists(LABELS):
        with open(LABELS) as f:
            return json.load(f)
    return {}


def save_labels(labels: dict) -> None:
    with open(LABELS, "w") as f:
        json.dump(labels, f, indent=2)


def main() -> int:
    queries = [q.strip() for q in open(QUERIES) if q.strip()]
    labels = load_labels()
    todo = [q for q in queries if q not in labels]
    print(f"{len(queries) - len(todo)}/{len(queries)} queries already labeled.\n")
    for n, q in enumerate(todo, 1):
        pool = {j["id"]: j for j in semantic(q, POOL) + keyword(q, POOL)}
        jobs = list(pool.values())
        random.Random(q).shuffle(jobs)
        print("=" * 70)
        print(f"[{n}/{len(todo)}] QUERY: {q}")
        print("=" * 70)
        for i, j in enumerate(jobs, 1):
            snippet = (j.get("description_snippet") or "")[:200].replace("\n", " ")
            print(f"{i:>2}. {j['title']} | {j['company']} | {j['location']}\n      {snippet}")
        while True:
            ans = input("\nRelevant numbers (e.g. 1 4 7) | Enter = none | s = skip query | q = save & quit: ").strip().lower()
            if ans == "q":
                print("Saved. Run again to continue.")
                return 0
            if ans == "s":
                break
            try:
                picks = {int(x) for x in ans.replace(",", " ").split()}
                if all(1 <= p <= len(jobs) for p in picks):
                    labels[q] = {"relevant": [jobs[p - 1]["id"] for p in sorted(picks)], "pool": [j["id"] for j in jobs]}
                    save_labels(labels)
                    break
                print("Number out of range, try again.")
            except ValueError:
                print("Type numbers separated by spaces, or Enter for none.")
    print("\nAll queries labeled. Next: python -m evals.run_eval")
    return 0


if __name__ == "__main__":
    sys.exit(main())
