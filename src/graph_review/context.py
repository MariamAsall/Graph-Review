from multiprocessing import context
import os
import subprocess
from fastembed import TextEmbedding
from neo4j import GraphDatabase
from qdrant_client import QdrantClient

from graph_review.diff import changed_functions, changed_lines
from graph_review.vectors import find_function_code
from graph_review.llm import ask_llm


def callers_from_graph(driver, name):
    records, _, _ = driver.execute_query(
        "MATCH (c:Function)-[:CALLS*1..5]->(f:Function {name: $name}) "
        "RETURN DISTINCT c.name AS name",
        name=name,
    )
    return [r["name"] for r in records]


def similar_from_vectors(qdrant, model, code, name):
    vector = next(model.embed([code])).tolist()
    hits = qdrant.query_points("code", query=vector, limit=3).points
    return [h.payload["name"] for h in hits if h.payload["name"] != name]


def build_context(use_graph=True, use_vectors=True):
    code = {f["name"]: f["code"] for f in find_function_code("shop")}
    driver = GraphDatabase.driver(
        os.environ["NEO4J_URI"],
        auth=(os.environ["NEO4J_USER"], os.environ["NEO4J_PASSWORD"]),
    )
    qdrant = QdrantClient(url="http://localhost:6333")
    model = TextEmbedding("BAAI/bge-small-en-v1.5")

    parts = []
    for name in changed_functions(changed_lines()):
        callers = callers_from_graph(driver, name) if use_graph else []
        similar = similar_from_vectors(qdrant, model, code[name], name) if use_vectors else []
        print(f"{name}: callers={callers} similar={similar}")
        for other in callers:
            parts.append(f"# {other} depends on {name}\n{code[other]}")
        for other in similar:
            if other not in callers:
                parts.append(f"# {other} has similar code to {name}\n{code[other]}")
    driver.close()
    return "\n\n".join(parts)


def main():
    diff = subprocess.run(
        ["git", "diff", "--", "shop/"], capture_output=True, text=True
    ).stdout
    context = build_context()
    review = ask_llm(
        "You are a code reviewer. Find real bugs in this diff. "
        "Also list each related function that will behave wrongly because of it.\n\n"
        f"DIFF:\n{diff}\n\nRELATED CODE:\n{context}"
    )
    for f in review.findings:
        print(f"[{f.severity}] {f.function}: {f.problem}")


if __name__ == "__main__":
    main()