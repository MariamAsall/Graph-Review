import json
from pathlib import Path

import pytest

from graph_review import real_benchmark
from graph_review.code_parser import Project

CASES = json.loads(Path("benchmark/real_bugs.json").read_text())


@pytest.fixture
def project(tmp_path):
    (tmp_path / "a.py").write_text(
        "class Cart:\n    def total(self): pass\n    def add(self): pass\n"
        "class Order:\n    def total(self): pass\n"
        "def checkout(): pass\n"
    )
    return Project(tmp_path)


def test_every_real_bug_is_complete():
    assert len({c["id"] for c in CASES}) == len(CASES)
    for case in CASES:
        assert set(case["changed"]) & set(case["affected"]), case["id"]
        assert len(case["affected"]) >= 2, case["id"]
        assert set(case["affected"]) <= set(case["dependents"]), case["id"]
        assert case["diff"].startswith("diff --git"), case["id"]


def test_names_from_the_llm_are_matched(project):
    match = real_benchmark.matching_functions
    assert match("Cart.total", project) == {"Cart.total"}
    assert match("`checkout()`", project) == {"checkout"}
    assert match("a.Cart.add", project) == {"add"}
    assert match("total", project) == {"Cart.total", "Order.total"}
    assert match("missing", project) == set()


def test_score(project):
    case = {
        "changed": ["add"], "affected": ["add", "checkout"],
        "dependents": ["add", "checkout", "Cart.total"],
    }
    result = real_benchmark.score(case, ["Cart.add", "Cart.total", "Order.total"], project)
    assert result["bug_found"] is True
    assert result["found"] == ["add"]        # checkout was missed
    assert result["confirmed"] == 2          # Order.total does not depend on add
    assert result["flagged"] == 3


def test_summary_adds_up_over_bugs():
    one = {"bug_found": True, "found": ["a"], "affected": 2, "flagged": 1, "confirmed": 1}
    two = {"bug_found": False, "found": [], "affected": 2, "flagged": 1, "confirmed": 0}
    result = real_benchmark.summary([one, two])
    assert result["bug_found"] == 0.5
    assert result["recall"] == 0.25
    assert result["confirmed"] == 0.5
