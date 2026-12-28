"""Read the call graph from Neo4j.

When GRAPH_FALLBACK=1 (set by the hosted demo in app.py), the same graph is
built in memory if Neo4j can't be reached, so a paused free database doesn't
take the demo down. Without it, a Neo4j problem is an error, as usual.
"""
import os

from neo4j import GraphDatabase

from graph_review.code_parser import load_project

MAX_HOPS = 5
_use_memory = False


def use_memory(reason):
    global _use_memory
    _use_memory = True
    print(f"Neo4j is unavailable ({type(reason).__name__}), using the in-memory graph")


def use_memory_for_benchmark():
    global _use_memory
    _use_memory = True


def memory_graph():
    project = load_project()
    return {
        "nodes": [{"name": f.name, "file": f.file} for f in project.functions.values()],
        "edges": [{"source": a, "target": b} for a, b in project.calls],
    }


def memory_callers(name):
    calls = load_project().calls
    found, current = [], {name}
    for _ in range(MAX_HOPS):
        current = {a for a, b in calls if b in current} - {name, *found}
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
    """Direct and indirect callers of a function, closest first."""
    return with_fallback(
        lambda: [r["name"] for r in query(
            "MATCH (f:Function {name: $name}), (c:Function) WHERE c <> f "
            f"MATCH path = shortestPath((c)-[:CALLS*1..{MAX_HOPS}]->(f)) "
            "RETURN c.name AS name ORDER BY length(path), name",
            name=name,
        )],
        lambda: memory_callers(name),
    )
