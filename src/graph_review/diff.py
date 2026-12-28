import os
import re
import subprocess

from graph_review.code_parser import load_project, project_settings


def git_diff(*options):
    """The diff of the project's source folder, against GRAPHREVIEW_BASE if it is set."""
    repo, source = project_settings()
    base = os.environ.get("GRAPHREVIEW_BASE")
    result = subprocess.run(
        ["git", "diff", *options, *([base] if base else []), "--", source],
        cwd=repo, capture_output=True, text=True,
    )
    if result.returncode != 0:
        raise RuntimeError(f"git diff failed in {repo.resolve()}: {result.stderr.strip()}")
    return result.stdout


def changed_lines(diff=None):
    if diff is None:
        diff = git_diff("-U0", "--relative")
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
    project = load_project()
    result = []
    for file, lines in changes.items():
        for name in project.functions_at(file, lines):
            if name not in result:
                result.append(name)
    return result


if __name__ == "__main__":
    changes = changed_lines()
    print("Changed lines:", changes)
    print("Changed functions:", changed_functions(changes))
