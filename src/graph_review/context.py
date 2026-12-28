from itertools import zip_longest

from fastembed import TextEmbedding

from graph_review.diff import changed_functions, changed_lines
from graph_review.graph_store import get_callers
from graph_review.vectors import find_function_code, get_qdrant

MAX_CONTEXT_CHARS = 12000   # about 3,000 tokens
MAX_NAMES_ONLY = 30


def similar_from_vectors(qdrant, model, code, name):
    vector = next(model.embed([code])).tolist()
    hits = qdrant.query_points("code", query=vector, limit=3).points
    return [h.payload["name"] for h in hits if h.payload["name"] != name]


def build_context(use_graph=True, use_vectors=True, changed=None):
    code = {f["name"]: f["code"] for f in find_function_code()}
    if changed is None:
        changed = changed_functions(changed_lines())
    changed = [name for name in changed if name in code]

    qdrant = get_qdrant() if use_vectors else None
    model = TextEmbedding("BAAI/bge-small-en-v1.5") if use_vectors else None

    callers, similar = {}, {}
    for name in changed:
        callers[name] = get_callers(name) if use_graph else []
        similar[name] = (
            similar_from_vectors(qdrant, model, code[name], name) if use_vectors else []
        )
        print(f"{name}: callers={callers[name]} similar={similar[name]}")

    # Take the closest caller of every changed function, then the next one, and so on.
    related, seen = [], set(changed)
    for row in zip_longest(*callers.values()):
        for name, other in zip(callers, row):
            if other and other not in seen:
                seen.add(other)
                related.append((other, f"depends on {name}"))
    dependent = len(related)
    for name in changed:
        for other in similar[name]:
            if other not in seen:
                seen.add(other)
                related.append((other, f"has similar code to {name}"))

    # A large project has too much related code for one prompt, so stop at a limit.
    parts, used, left_out = [], 0, []
    for i, (other, reason) in enumerate(related):
        part = f"# {other} {reason}\n{code.get(other, '')}"
        if used + len(part) <= MAX_CONTEXT_CHARS:
            parts.append(part)
            used += len(part)
        elif i < dependent and len(left_out) < MAX_NAMES_ONLY:
            left_out.append(f"# {other} {reason} (code not shown)")
    if left_out:
        parts.append("\n".join(left_out))
    return "\n\n".join(parts)
