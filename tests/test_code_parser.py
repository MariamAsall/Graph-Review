import subprocess

import pytest

from graph_review import context, diff
from graph_review.code_parser import Project

FILES = {
    "pkg/__init__.py": "from .tools import helper\n",
    "pkg/tools.py": '''
import json


def helper(x):
    return json.loads(x)


async def fetch():
    return helper("1")
''',
    "pkg/shapes.py": '''
from pkg import helper
from . import tools as t


class Shape:
    def __init__(self):
        self.area()

    def area(self):
        return 0

    def show(self):
        return self.area()


class Box(Shape):
    def __init__(self):
        super().__init__()

    def area(self):
        return helper(3)


class Drawing:
    def __init__(self):
        self.box = Box()

    def show(self, data: dict):
        data.get("x")
        return self.box.area()


def main(shape: Shape | None):
    def inner():
        return t.helper(1)

    inner()
    shape.show()
    return Drawing()
''',
    "tests/test_x.py": "def test_ignored():\n    pass\n",
    "broken.py": "def oops(:\n",
}


@pytest.fixture
def repo(tmp_path):
    for name, text in FILES.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    return tmp_path


def test_every_function_gets_a_unique_name(repo):
    names = set(Project(repo).by_name)
    assert {"helper", "fetch", "main", "inner"} <= names
    assert {"Shape.area", "Box.area", "Shape.show", "Drawing.show"} <= names
    assert "area" not in names
    assert "test_ignored" not in names


def test_same_name_in_two_files_includes_the_file(tmp_path):
    (tmp_path / "a.py").write_text("def run(): pass\n")
    (tmp_path / "b.py").write_text("def run(): pass\n")
    assert set(Project(tmp_path).by_name) == {"a.py::run", "b.py::run"}


def test_calls_go_to_the_right_function(repo):
    calls = set(Project(repo).calls)
    assert ("fetch", "helper") in calls               # async function
    assert ("Box.area", "helper") in calls            # re-exported by __init__.py
    assert ("inner", "helper") in calls               # module alias
    assert ("main", "inner") in calls                 # function inside a function
    assert ("Box.__init__", "Shape.__init__") in calls  # super()
    assert ("main", "Drawing.__init__") in calls      # creating an object
    assert ("main", "Shape.show") in calls            # type annotation
    assert ("Drawing.show", "Box.area") in calls      # self.box = Box()
    assert ("Shape.show", "Box.area") in calls        # a subclass may replace the method


def test_same_name_functions_are_not_mixed_up(repo):
    calls = set(Project(repo).calls)
    assert ("main", "Drawing.show") not in calls
    assert ("Drawing.show", "Shape.area") not in calls


def test_shop_graph_size():
    project = Project(".", "shop")
    assert len(project.functions) == 23
    assert len(project.calls) == 22


def test_review_finds_changed_functions_in_another_repo(repo, monkeypatch):
    def git(*args):
        subprocess.run(
            ["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args],
            cwd=repo, check=True, capture_output=True,
        )

    git("init")
    git("add", ".")
    git("commit", "-m", "first")
    shapes = repo / "pkg/shapes.py"
    shapes.write_text(shapes.read_text().replace("helper(3)", "helper(4)"))
    monkeypatch.setenv("GRAPHREVIEW_REPO", str(repo))
    monkeypatch.setenv("GRAPHREVIEW_SOURCE", ".")
    monkeypatch.delenv("GRAPHREVIEW_BASE", raising=False)
    assert diff.changed_functions(diff.changed_lines()) == ["Box.area"]


def test_long_context_keeps_the_closest_callers(monkeypatch):
    names = [f"caller{i}" for i in range(100)]
    monkeypatch.setattr(context, "find_function_code", lambda: [
        {"name": n, "file": "x.py", "code": "x" * 1000} for n in ["changed", *names]
    ])
    monkeypatch.setattr(context, "get_callers", lambda name: names)
    text = context.build_context(use_vectors=False, changed=["changed"])
    assert "# caller0 depends on changed\nxxx" in text
    assert "# caller30 depends on changed (code not shown)" in text
    assert len(text) < context.MAX_CONTEXT_CHARS + 3000
