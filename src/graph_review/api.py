import ast
import difflib
import json
import os
import subprocess
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from neo4j import GraphDatabase
from pydantic import BaseModel

from graph_review.agents import build_graph
from graph_review.llm import Review

app = FastAPI(title="GraphReview")
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.environ.get("ALLOWED_ORIGINS", "http://localhost:5173").split(","),
    allow_methods=["*"],
    allow_headers=["*"],
)

CASES = {c["id"]: c for c in json.loads(Path("benchmark/cases.json").read_text())}

# Demo cases never change, so their reviews are cached to save LLM quota.
REVIEW_CACHE = {}


class ReviewRequest(BaseModel):
    case_id: str | None = None
    use_graph: bool = True
    use_vectors: bool = True


def function_containing(file, text):
    source = Path(file).read_text()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.FunctionDef) and text in ast.get_source_segment(source, node):
            return node.name
    return None


def diff_for_case(case):
    original = Path(case["file"]).read_text()
    modified = original.replace(case["old"], case["new"])
    return "".join(difflib.unified_diff(
        original.splitlines(keepends=True), modified.splitlines(keepends=True),
        fromfile="a/" + case["file"], tofile="b/" + case["file"],
    ))


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/cases")
def cases():
    return [
        {"id": c["id"], "file": c["file"], "old": c["old"], "new": c["new"]}
        for c in CASES.values()
    ]


@app.post("/review", response_model=Review)
def review(request: ReviewRequest):
    state = {"use_graph": request.use_graph, "use_vectors": request.use_vectors}

    if request.case_id:
        case = CASES.get(request.case_id)
        if case is None:
            raise HTTPException(status_code=404, detail="Unknown case")
        state["diff"] = diff_for_case(case)
        state["changed"] = [function_containing(case["file"], case["old"])]
    else:
        state["diff"] = subprocess.run(
            ["git", "diff", "--", "shop/"], capture_output=True, text=True
        ).stdout

    if not state["diff"]:
        return Review(findings=[])
    key = (request.case_id, request.use_graph, request.use_vectors)
    if request.case_id and key in REVIEW_CACHE:
        return REVIEW_CACHE[key]
    try:
        result = build_graph().invoke(state)["final"]
    except Exception as error:
        if "rate_limit" in str(error) or "429" in str(error):
            raise HTTPException(status_code=429, detail="Free LLM quota used up, try again later")
        raise
    if request.case_id:
        REVIEW_CACHE[key] = result
    return result


@app.get("/graph")
def graph():
    driver = GraphDatabase.driver(
        os.environ["NEO4J_URI"],
        auth=(os.environ["NEO4J_USER"], os.environ["NEO4J_PASSWORD"]),
    )
    nodes, _, _ = driver.execute_query(
        "MATCH (f:Function) RETURN f.name AS name, f.file AS file"
    )
    edges, _, _ = driver.execute_query(
        "MATCH (a:Function)-[:CALLS]->(b:Function) "
        "RETURN a.name AS source, b.name AS target"
    )
    driver.close()
    return {"nodes": [n.data() for n in nodes], "edges": [e.data() for e in edges]}
