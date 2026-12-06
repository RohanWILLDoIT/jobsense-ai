"""Run:  python -m tests.test_metrics"""
from evals.metrics import hit_at_k, precision_at_k, rrf


def test_precision():
    assert precision_at_k([1, 2, 3, 4], {1, 3}, 3) == 2 / 3
    assert precision_at_k([9, 8], {1}, 3) == 0.0
    assert precision_at_k([1], {1}, 3) == 1 / 3          # fewer than k results is not rewarded


def test_hit():
    assert hit_at_k([5, 6, 7, 1], {1}, 3) == 0.0         # relevant job is 4th, outside top 3
    assert hit_at_k([5, 1], {1}, 3) == 1.0


def test_rrf_merges_lists():
    # job 2 is high in both lists, so it should win; job 9 appears in only one
    merged = rrf([[1, 2, 3], [2, 4, 1]])
    assert merged[0] in (1, 2) and merged[:2] == [2, 1]
    assert set(merged) == {1, 2, 3, 4}


if __name__ == "__main__":
    tests = [v for k, v in dict(globals()).items() if k.startswith("test_")]
    for t in tests:
        t()
        print("ok", t.__name__)
    print(f"{len(tests)} tests passed")
