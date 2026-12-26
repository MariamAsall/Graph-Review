from fastembed import TextEmbedding

from graph_review.diff import changed_functions, changed_lines
from graph_review.graph_store import get_callers
from graph_review.vectors import find_function_code, get_qdrant


def similar_from_vectors(qdrant, model, code, name):
    vector = next(model.embed([code])).tolist()
    hits = qdrant.query_points("code", query=vector, limit=3).points
    return [h.payload["name"] for h in hits if h.payload["name"] != name]


def build_context(use_graph=True, use_vectors=True, changed=None):
    code = {f["name"]: f["code"] for f in find_function_code("shop")}
    qdrant = get_qdrant()
    model = TextEmbedding("BAAI/bge-small-en-v1.5")

    if changed is None:
        changed = changed_functions(changed_lines())

    parts = []
    for name in changed:
        callers = get_callers(name) if use_graph else []
        similar = similar_from_vectors(qdrant, model, code[name], name) if use_vectors else []
        print(f"{name}: callers={callers} similar={similar}")
        for other in callers:
            parts.append(f"# {other} depends on {name}\n{code[other]}")
        for other in similar:
            if other not in callers:
                parts.append(f"# {other} has similar code to {name}\n{code[other]}")
    return "\n\n".join(parts)