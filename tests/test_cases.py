import json
from pathlib import Path

from graph_review.code_parser import Project

CASES = json.loads(Path("benchmark/cases.json").read_text())
FUNCTION_NAMES = set(Project(".", "shop").by_name)


def test_every_planted_change_matches_exactly_once():
    for case in CASES:
        source = Path(case["file"]).read_text()
        assert source.count(case["old"]) == 1, case["id"]


def test_expected_functions_exist():
    for case in CASES:
        for name in case["expected"]:
            assert name in FUNCTION_NAMES, (case["id"], name)
