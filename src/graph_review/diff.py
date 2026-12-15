import os
import ast
import re
import subprocess
from pathlib import Path


def changed_lines():
    base = os.environ.get("GRAPHREVIEW_BASE")
    cmd = ["git", "diff", "-U0"] + ([base] if base else []) + ["--", "shop/"]
    diff = subprocess.run(cmd, capture_output=True, text=True).stdout

    changes = {}
    current_file = None
    for line in diff.splitlines():
        if line.startswith("+++ "):
            current_file = line[6:] if line.startswith("+++ b/") else None
        elif line.startswith("@@") and current_file:
            match = re.match(r"@@ -\S+ \+(\d+)(?:,(\d+))? @@", line)
            start = int(match.group(1))
            count = int(match.group(2) or 1)
            lines = range(start, start + max(count, 1))
            changes.setdefault(current_file, set()).update(lines)
    return changes


def changed_functions(changes):
    result = []
    for file, lines in changes.items():
        if not file.endswith(".py"):
            continue
        tree = ast.parse(Path(file).read_text())
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef):
                fn_lines = set(range(node.lineno, node.end_lineno + 1))
                if fn_lines & lines:
                    result.append(node.name)
    return result


if __name__ == "__main__":
    changes = changed_lines()
    print("Changed lines:", changes)
    print("Changed functions:", changed_functions(changes))