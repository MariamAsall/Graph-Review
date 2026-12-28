import json
from pathlib import Path

import pytest

from graph_review import graph_store


@pytest.fixture(autouse=True)
def no_neo4j(monkeypatch):
    monkeypatch.setattr(graph_store, "_use_memory", False)
    monkeypatch.setenv("NEO4J_URI", "bolt://localhost:1")
    monkeypatch.setenv("NEO4J_USER", "neo4j")
    monkeypatch.setenv("NEO4J_PASSWORD", "wrong")


def test_fallback_finds_the_affected_functions(monkeypatch):
    monkeypatch.setenv("GRAPH_FALLBACK", "1")
    case = json.loads(Path("benchmark/cases.json").read_text())[0]
    callers = graph_store.get_callers("apply_discount")
    assert {"apply_discount", *callers} == set(case["expected"])


def test_fallback_returns_the_whole_graph(monkeypatch):
    monkeypatch.setenv("GRAPH_FALLBACK", "1")
    graph = graph_store.get_graph()
    assert len(graph["nodes"]) == 23
    assert len(graph["edges"]) == 22


def test_without_fallback_a_neo4j_problem_is_an_error(monkeypatch):
    monkeypatch.delenv("GRAPH_FALLBACK", raising=False)
    with pytest.raises(Exception):
        graph_store.get_graph()
