from graph_review.graph_loader import find_calls, find_functions

SAMPLE = '''
def helper(x):
    return x * 2


class Box:
    def size(self):
        return helper(3)


def main():
    box = Box()
    return box.size() + helper(1) + len("abc")
'''


def write_sample(tmp_path):
    (tmp_path / "sample.py").write_text(SAMPLE)
    return tmp_path


def test_find_functions_includes_methods(tmp_path):
    names = {f["name"] for f in find_functions(write_sample(tmp_path))}
    assert names == {"helper", "size", "main"}


def test_find_calls_handles_names_and_methods(tmp_path):
    folder = write_sample(tmp_path)
    names = {f["name"] for f in find_functions(folder)}
    calls = {(c["caller"], c["callee"]) for c in find_calls(folder, names)}
    assert ("size", "helper") in calls   # plain call
    assert ("main", "size") in calls     # method call: box.size()
    assert ("main", "helper") in calls
    assert all(callee != "len" for _, callee in calls)  # builtins ignored


def test_shop_graph_size():
    functions = find_functions("shop")
    names = {f["name"] for f in functions}
    calls = {(c["caller"], c["callee"]) for c in find_calls("shop", names)}
    assert len(functions) == 23
    assert len(calls) == 21
