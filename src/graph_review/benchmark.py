import json
import subprocess
import time
from pathlib import Path

from graph_review.agents import build_graph
from graph_review.metrics import precision_recall_f1

import mlflow
from graph_review.llm import MODEL

CASES = Path("benchmark/cases.json")
MODES = {
    "diff_only":    (False, False),
    "vector":       (False, True),
    "graph":        (True, False),
    "graph+vector": (True, True),
}


def run_case(case, use_graph, use_vectors):
    path = Path(case["file"])
    original = path.read_text()
    if case["old"] not in original:
        raise ValueError(f"{case['id']}: text not found in {path}")
    path.write_text(original.replace(case["old"], case["new"]))
    try:
        diff = subprocess.run(
            ["git", "diff", "--", "shop/"], capture_output=True, text=True
        ).stdout
        result = build_graph().invoke(
            {"diff": diff, "use_graph": use_graph, "use_vectors": use_vectors}
        )
        return sorted({f.function for f in result["final"].findings})
    finally:
        path.write_text(original)


def run_mode(cases, use_graph, use_vectors):
    expected, predicted = [], []
    for case in cases:
        got = run_case(case, use_graph, use_vectors)
        print(f"  {case['id']}: expected={sorted(case['expected'])} got={got}")
        expected.append(case["expected"])
        predicted.append(got)
        time.sleep(15)
    return precision_recall_f1(expected, predicted)


def main():
    cases = json.loads(CASES.read_text())
    results = {}
    for mode, (use_graph, use_vectors) in MODES.items():
        print(f"\n=== {mode} ===")
        results[mode] = run_mode(cases, use_graph, use_vectors)

    print(f"\n{'mode':<14}{'precision':>10}{'recall':>8}{'f1':>6}")
    for mode, s in results.items():
        print(f"{mode:<14}{s['precision']:>10.2f}{s['recall']:>8.2f}{s['f1']:>6.2f}")
        mlflow.set_tracking_uri("sqlite:///mlflow.db")
    mlflow.set_experiment("graphreview-benchmark")
    for mode, scores in results.items():
        use_graph, use_vectors = MODES[mode]
        with mlflow.start_run(run_name=mode):
            mlflow.log_params({
                "mode": mode,
                "model": MODEL,
                "use_graph": use_graph,
                "use_vectors": use_vectors,
                "cases": len(cases),
            })
            mlflow.log_metrics(scores)
    return results