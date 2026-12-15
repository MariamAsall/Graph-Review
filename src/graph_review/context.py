import os

from fastembed import TextEmbedding
from neo4j import GraphDatabase
from qdrant_client import QdrantClient

from graph_review.diff import changed_functions, changed_lines
from graph_review.vectors import find_function_code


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


def build_context(use_graph=True, use_vectors=True, changed=None):
    code = {f["name"]: f["code"] for f in find_function_code("shop")}
    driver = GraphDatabase.driver(
        os.environ["NEO4J_URI"],
        auth=(os.environ["NEO4J_USER"], os.environ["NEO4J_PASSWORD"]),
    )
    qdrant = QdrantClient(
        url=os.environ.get("QDRANT_URL", "http://localhost:6333"),
        api_key=os.environ.get("QDRANT_API_KEY"),
    )
    model = TextEmbedding("BAAI/bge-small-en-v1.5")

    if changed is None:
        changed = changed_functions(changed_lines())

    parts = []
    for name in changed:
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
