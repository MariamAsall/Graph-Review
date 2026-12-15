import json
import subprocess
import time
from pathlib import Path

from graph_review.agents import build_graph

CASES = Path("benchmark/cases.json")


def run_case(case):
    path = Path(case["file"])
    original = path.read_text()
    if case["old"] not in original:
        raise ValueError(f"{case['id']}: text not found in {path}")

    path.write_text(original.replace(case["old"], case["new"]))
    try:
        diff = subprocess.run(
            ["git", "diff", "--", "shop/"], capture_output=True, text=True
        ).stdout
        result = build_graph().invoke({"diff": diff})
        return sorted({f.function for f in result["final"].findings})
    finally:
        path.write_text(original)


def main():
    for case in json.loads(CASES.read_text()):
        predicted = run_case(case)
        print(f"{case['id']}: expected={sorted(case['expected'])} got={predicted}")
        time.sleep(15)