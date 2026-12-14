import ast
import os
from pathlib import Path
from neo4j import GraphDatabase

URI = os.environ["NEO4J_URI"]
AUTH = (os.environ["NEO4J_USER"], os.environ["NEO4J_PASSWORD"])

def find_functions(folder):
    functions = []
    for path in Path(folder).rglob("*.py"):
        tree = ast.parse(path.read_text())
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef):
                functions.append({"name": node.name, "file": str(path)})
    return functions


def main():
    functions = find_functions("shop")

    driver = GraphDatabase.driver(URI, auth=AUTH)
    driver.verify_connectivity()
    print("Connected to Neo4j")

    for fn in functions:
        driver.execute_query(
            "MERGE (f:Function {name: $name}) SET f.file = $file",
            name=fn["name"], file=fn["file"],
        )

    driver.close()
    print(f"Saved {len(functions)} functions")


if __name__ == "__main__":
    main()