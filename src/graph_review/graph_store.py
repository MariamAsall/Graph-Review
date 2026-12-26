"""Read the call graph from Neo4j.

When GRAPH_FALLBACK=1 (set by the hosted demo in app.py), the same graph is
built in memory if Neo4j can't be reached, so a paused free database doesn't
take the demo down. Without it, a Neo4j problem is an error, as usual.
"""
import os

from neo4j import GraphDatabase

from graph_review.graph_loader import find_calls, find_functions

MAX_HOPS = 5
_use_memory = False


def use_memory(reason):
    global _use_memory
    _use_memory = True
    print(f"Neo4j is unavailable ({type(reason).__name__}), using the in-memory graph")


def memory_graph():
    functions = {f["name"]: f for f in find_functions("shop")}
    edges = {(c["caller"], c["callee"]) for c in find_calls("shop", set(functions))}
    return {
        "nodes": list(functions.values()),
        "edges": [{"source": a, "target": b} for a, b in sorted(edges)],
    }


def memory_callers(name):
    edges = memory_graph()["edges"]
    found, current = [], {name}
    for _ in range(MAX_HOPS):
        current = {e["source"] for e in edges if e["target"] in current} - set(found)
        found.extend(sorted(current))
    return found


def query(cypher, **params):
    with GraphDatabase.driver(
        os.environ["NEO4J_URI"],
        auth=(os.environ["NEO4J_USER"], os.environ["NEO4J_PASSWORD"]),
    ) as driver:
        driver.verify_connectivity()
        records, _, _ = driver.execute_query(cypher, **params)
    return [r.data() for r in records]


def with_fallback(from_neo4j, from_memory):
    if _use_memory:
        return from_memory()
    try:
        return from_neo4j()
    except Exception as error:
        if os.environ.get("GRAPH_FALLBACK") != "1":
            raise
        use_memory(error)
        return from_memory()


def get_graph():
    return with_fallback(
        lambda: {
            "nodes": query("MATCH (f:Function) RETURN f.name AS name, f.file AS file"),
            "edges": query(
                "MATCH (a:Function)-[:CALLS]->(b:Function) "
                "RETURN a.name AS source, b.name AS target"
            ),
        },
        memory_graph,
    )


def get_callers(name):
    return with_fallback(
        lambda: [r["name"] for r in query(
            f"MATCH (c:Function)-[:CALLS*1..{MAX_HOPS}]->(f:Function {{name: $name}}) "
            "RETURN DISTINCT c.name AS name",
            name=name,
        )],
        lambda: memory_callers(name),
    )
