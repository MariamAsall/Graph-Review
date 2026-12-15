import ast
from pathlib import Path

for path in sorted(Path("shop").glob("*.py")):
    tree = ast.parse(path.read_text())
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef):
            print(path, node.name)