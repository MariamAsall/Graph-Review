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


def find_calls(folder, function_names):
    calls = []
    for path in Path(folder).rglob("*.py"):
        tree = ast.parse(path.read_text())
        for fn in ast.walk(tree):
            if not isinstance(fn, ast.FunctionDef):
                continue
            for node in ast.walk(fn):
                if isinstance(node, ast.Call):
                    if isinstance(node.func, ast.Name):
                        callee = node.func.id
                    elif isinstance(node.func, ast.Attribute):
                            callee = node.func.attr
                    else:
                            continue
                    if callee in function_names and callee != fn.name:
                            calls.append({"caller": fn.name, "callee": callee})
    return calls

def main():
    functions = find_functions("shop")

    driver = GraphDatabase.driver(URI, auth=AUTH)
    driver.verify_connectivity()
    print("Connected to Neo4j")
    driver.execute_query("MATCH (n) DETACH DELETE n")

    for fn in functions:
        driver.execute_query(
            "MERGE (f:Function {name: $name}) SET f.file = $file",
            name=fn["name"], file=fn["file"],
        )

    print(f"Saved {len(functions)} functions")


    names = {fn["name"] for fn in functions}
    calls = find_calls("shop", names)

    for call in calls:
        driver.execute_query(
            """
            MATCH (a:Function {name: $caller}), (b:Function {name: $callee})
            MERGE (a)-[:CALLS]->(b)
            """,
            caller=call["caller"], callee=call["callee"],
        )

    print(f"Saved {len(calls)} calls")

    driver.close()

if __name__ == "__main__":
    main()