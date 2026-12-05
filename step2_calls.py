import ast
from pathlib import Path

functions = {}   # function name -> file it lives in
calls = []       # list of (caller, callee) arrows

# Round 1: find every function and remember where it lives
for path in sorted(Path("shop").glob("*.py")):
    tree = ast.parse(path.read_text())
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef):
            functions[node.name] = str(path)

# Round 2: look inside each function for calls to our functions
for path in sorted(Path("shop").glob("*.py")):
    tree = ast.parse(path.read_text())
    for fn in ast.walk(tree):
        if not isinstance(fn, ast.FunctionDef):
            continue
        for node in ast.walk(fn):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                callee = node.func.id
                if callee in functions:
                    calls.append((fn.name, callee))

print("Functions:", functions)
print("Calls:")
for caller, callee in calls:
    print(f"  {caller}  -->  {callee}")