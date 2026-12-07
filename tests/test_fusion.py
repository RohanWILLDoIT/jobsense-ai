"""Run:  python -m tests.test_fusion"""
from app.fusion import rrf, rrf_scores


def test_agreement_wins():
    assert rrf([[1, 2, 3], [2, 4, 1]])[:2] == [2, 1]


def test_job_in_one_list_still_appears():
    assert set(rrf([[1, 2], [3]])) == {1, 2, 3}


def test_scores_add_up():
    s = rrf_scores([[1, 2], [1, 3]])
    assert s[1] > s[2] and s[1] > s[3] and s[2] == s[3]


def test_empty():
    assert rrf([[], []]) == []


if __name__ == "__main__":
    tests = [v for k, v in dict(globals()).items() if k.startswith("test_")]
    for t in tests:
        t()
        print("ok", t.__name__)
    print(f"{len(tests)} tests passed")
