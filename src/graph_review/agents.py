from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from graph_review.code_parser import project_settings
from graph_review.context import build_context
from graph_review.diff import changed_functions, changed_lines, git_diff
from graph_review.llm import Review, ask_llm

MAX_DIFF_CHARS = 8000


class State(TypedDict, total=False):
    diff: str
    changed: list[str]
    use_graph: bool
    use_vectors: bool
    context: str
    draft: Review
    final: Review


def context_agent(state: State):
    changed = state.get("changed")
    if changed is None:
        changed = changed_functions(changed_lines())
    return {
        "changed": changed,
        "context": build_context(state["use_graph"], state["use_vectors"], changed),
    }


def reviewer_agent(state: State):
    review = ask_llm(
        "You are a code reviewer. Find real bugs in this diff, and list each "
        "related function that will behave wrongly because of it. Write function "
        "names exactly as they appear below.\n\n"
        f"CHANGED FUNCTIONS: {', '.join(state['changed'])}\n\n"
        f"DIFF:\n{state['diff']}\n\nRELATED CODE:\n{state['context']}"
    )
    return {"draft": review}


def verifier_agent(state: State):
    review = ask_llm(
        "You are a strict verifier. Below are findings from a code review. "
        "Remove guesses, duplicates and findings that contradict the code. "
        "IMPORTANT: a function that calls the changed function (directly or "
        "through other functions) and uses its result IS affected, even if its "
        "own code did not change. Keep those findings; the RELATED CODE "
        "section marks them with 'depends on'. If the changed function "
        "itself has a bug, keep that finding too.\n\n"
        f"FINDINGS:\n{state['draft'].model_dump_json()}\n\n"
        f"DIFF:\n{state['diff']}\n\nRELATED CODE:\n{state['context']}"
    )
    return {"final": review}


def build_graph():
    graph = StateGraph(State)
    graph.add_node("context", context_agent)
    graph.add_node("reviewer", reviewer_agent)
    graph.add_node("verifier", verifier_agent)
    graph.add_edge(START, "context")
    graph.add_edge("context", "reviewer")
    graph.add_edge("reviewer", "verifier")
    graph.add_edge("verifier", END)
    return graph.compile()


def main():
    diff = git_diff()
    if not diff:
        repo, source = project_settings()
        print(f"No changes in {repo / source}")
        return
    if len(diff) > MAX_DIFF_CHARS:
        print(f"The diff is long, so only its first {MAX_DIFF_CHARS} characters are reviewed")
        diff = diff[:MAX_DIFF_CHARS]

    result = build_graph().invoke({"diff": diff, "use_graph": True, "use_vectors": True})

    print(f"Reviewer found {len(result['draft'].findings)}, "
          f"verifier kept {len(result['final'].findings)}\n")
    for f in result["final"].findings:
        print(f"[{f.severity}] {f.function}: {f.problem}")


if __name__ == "__main__":
    main()
