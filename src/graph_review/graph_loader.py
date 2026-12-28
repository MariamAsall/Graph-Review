import os

from neo4j import GraphDatabase

from graph_review.code_parser import load_project

BATCH = 1000


def main():
    project = load_project()
    functions = [{"name": f.name, "file": f.file} for f in project.functions.values()]
    calls = [{"caller": a, "callee": b} for a, b in project.calls]

    driver = GraphDatabase.driver(
        os.environ["NEO4J_URI"],
        auth=(os.environ["NEO4J_USER"], os.environ["NEO4J_PASSWORD"]),
    )
    driver.verify_connectivity()
    print("Connected to Neo4j")
    driver.execute_query("MATCH (n) DETACH DELETE n")
    driver.execute_query(
        "CREATE INDEX function_name IF NOT EXISTS FOR (f:Function) ON (f.name)"
    )

    for i in range(0, len(functions), BATCH):
        driver.execute_query(
            "UNWIND $rows AS row MERGE (f:Function {name: row.name}) SET f.file = row.file",
            rows=functions[i:i + BATCH],
        )
    print(f"Saved {len(functions)} functions")

    for i in range(0, len(calls), BATCH):
        driver.execute_query(
            """
            UNWIND $rows AS row
            MATCH (a:Function {name: row.caller}), (b:Function {name: row.callee})
            MERGE (a)-[:CALLS]->(b)
            """,
            rows=calls[i:i + BATCH],
        )
    print(f"Saved {len(calls)} calls")

    driver.close()


if __name__ == "__main__":
    main()
