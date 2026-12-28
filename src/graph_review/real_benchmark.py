"""Benchmark on real bugs from open-source projects (the BugsInPy dataset).

Each case takes the version of a project where the bug is fixed and puts the
bug back. The reviewer sees that change and must say which functions it breaks.

The expected answer was recorded, not written by hand: the project's own test
that fails because of the bug was run, and every project function between the
test and the bug was noted ("affected"). "dependents" comes from the same
recording over many more of the project's tests.

Every answer is saved, so the run can stop and continue later.
"""
import hashlib
import json
import os
import subprocess
from pathlib import Path

import numpy as np
from groq import APIConnectionError, RateLimitError

from graph_review import graph_store, llm, vectors
from graph_review.agents import build_graph
from graph_review.code_parser import load_project
from graph_review.diff import changed_functions, changed_lines

CASES = Path("benchmark/real_bugs.json")
RESULTS = Path("benchmark/real_results.json")
WORK = Path(".benchmark")
MODES = {
    "diff_only":    (False, False),
    "graph+vector": (True, True),
    "vector":       (False, True),
    "graph":        (True, False),
}


def git(repo, *args, text=None):
    result = subprocess.run(
        ["git", *args], cwd=repo, input=text, capture_output=True, text=True
    )
    if result.returncode != 0:
        raise RuntimeError(f"git {args[0]} failed: {result.stderr.strip()[-300:]}")


def prepare(case):
    """Download the fixed version of the project and put the bug back."""
    repo = WORK / "repos" / case["id"]
    if not (repo / ".git").exists():
        repo.mkdir(parents=True, exist_ok=True)
        git(repo, "init", "--quiet")
    try:
        git(repo, "cat-file", "-e", case["commit"] + "^{commit}")
    except RuntimeError:
        git(repo, "fetch", "--quiet", "--depth", "1", case["repo"], case["commit"])
    git(repo, "checkout", "--quiet", "--force", case["commit"])
    git(repo, "apply", "--whitespace=nowarn", "-", text=case["diff"])
    return repo


def embed(functions):
    """Embed functions, reusing the saved vectors of code that was seen before."""
    folder = WORK / "vectors"
    folder.mkdir(parents=True, exist_ok=True)
    files = [
        folder / (hashlib.sha256(f["code"].encode()).hexdigest() + ".npy") for f in functions
    ]
    new = {file: f["code"] for file, f in zip(files, functions) if not file.exists()}
    if new:
        print(f"  embedding {len(new)} functions, this can take a few minutes")
        model = vectors.TextEmbedding("BAAI/bge-small-en-v1.5")
        for file, vector in zip(new, model.embed(list(new.values()), batch_size=16)):
            np.save(file, vector)
    return [np.load(file) for file in files]


def matching_functions(name, project):
    """Functions the LLM may mean by a name such as "Cart.total()" or "total"."""
    name = name.strip().strip("`").split("(")[0]
    if name in project.by_name:
        return {name}
    short = name.split("::")[-1]
    return {
        f.name for f in project.functions.values()
        if f.qualname == short or f.qualname.endswith("." + short)
        or short.endswith("." + f.qualname)
    }


def score(case, flagged, project):
    affected, changed = set(case["affected"]), set(case["changed"])
    known = affected | changed | set(case["dependents"])
    found, confirmed = set(), 0
    for name in flagged:
        possible = matching_functions(name, project)
        found |= possible & affected if len(possible & affected) == 1 else set()
        confirmed += bool(possible & known)
    return {
        "bug_found": bool(found & changed),
        "found": sorted(found),
        "affected": len(affected),
        "flagged": len(flagged),
        "confirmed": confirmed,
    }


def summary(results):
    count = len(results)
    affected = sum(r["affected"] for r in results)
    flagged = sum(r["flagged"] for r in results)
    return {
        "bugs": count,
        "bug_found": sum(r["bug_found"] for r in results) / count,
        "recall": sum(len(r["found"]) for r in results) / affected,
        "confirmed": sum(r["confirmed"] for r in results) / flagged if flagged else 0.0,
        "flagged_per_bug": flagged / count,
    }


def load_results():
    return json.loads(RESULTS.read_text()) if RESULTS.exists() else {}


def print_table(results, cases, modes):
    """Compare the modes on the bugs that every mode has finished."""
    done = {m: results.get(llm.MODEL, {}).get(m, {}) for m in modes}
    ids = [c["id"] for c in cases if all(c["id"] in done[m] for m in modes)]
    if not ids:
        print("\nNo bug is finished in every mode yet.")
        return {}
    table = {m: summary([done[m][i] for i in ids]) for m in modes}
    print(f"\n{len(ids)} of {len(cases)} real bugs, model {llm.MODEL}")
    print(f"{'mode':<14}{'bug found':>11}{'recall':>8}{'confirmed':>11}{'flagged/bug':>13}")
    for mode, s in table.items():
        print(f"{mode:<14}{s['bug_found']:>11.2f}{s['recall']:>8.2f}"
              f"{s['confirmed']:>11.2f}{s['flagged_per_bug']:>13.1f}")
    return table


def log_to_mlflow(table, cases):
    import mlflow

    mlflow.set_tracking_uri("sqlite:///mlflow.db")
    mlflow.set_experiment("graphreview-real-bugs")
    for mode, scores in table.items():
        with mlflow.start_run(run_name=mode):
            mlflow.log_params({"mode": mode, "model": llm.MODEL, "cases": len(cases)})
            mlflow.log_metrics(scores)


def run_case(case, missing, results):
    print(f"\n{case['id']}")
    repo = prepare(case)
    os.environ["GRAPHREVIEW_REPO"] = str(repo)
    os.environ["GRAPHREVIEW_SOURCE"] = case["source"]
    project = load_project()
    changed = changed_functions(changed_lines())
    if any(MODES[mode][1] for mode in missing):
        functions = vectors.find_function_code()
        vectors.save_functions(functions, embed(functions))

    for mode in missing:
        use_graph, use_vectors = MODES[mode]
        review = build_graph().invoke({
            "diff": case["diff"], "changed": changed,
            "use_graph": use_graph, "use_vectors": use_vectors,
        })["final"]
        flagged = sorted({f.function for f in review.findings})
        result = {**score(case, flagged, project), "answer": flagged}
        results.setdefault(llm.MODEL, {}).setdefault(mode, {})[case["id"]] = result
        RESULTS.write_text(json.dumps(results, indent=1) + "\n")
        print(f"  {mode}: bug found={result['bug_found']}, "
              f"affected {len(result['found'])}/{result['affected']}, answer={flagged}")


def main(limit=None, all_modes=False):
    # Each bug has its own graph. Reading it from memory leaves your Neo4j and
    # Qdrant data alone, and gives the same callers as Neo4j.
    os.environ["QDRANT_URL"] = ":memory:"
    graph_store.use_memory_for_benchmark()

    cases = json.loads(CASES.read_text())[:limit]
    modes = list(MODES) if all_modes else ["diff_only", "graph+vector"]
    results = load_results()
    complete = True
    for case in cases:
        done = results.get(llm.MODEL, {})
        missing = [m for m in modes if case["id"] not in done.get(m, {})]
        if not missing:
            continue
        try:
            run_case(case, missing, results)
        except RateLimitError:
            print("\nThe free LLM quota is used up. Your results are saved: "
                  "run the same command later to continue.")
            complete = False
            break
        except (APIConnectionError, RuntimeError) as error:
            print(f"  skipped for now: {error}")
            complete = False
    table = print_table(results, cases, modes)
    if complete and table:
        log_to_mlflow(table, cases)
        print("\nFinished. The scores are saved in MLflow.")
    elif table:
        print("\nNot finished yet. Run the same command again to continue.")
