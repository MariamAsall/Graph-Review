import os
import subprocess

from fastapi import FastAPI
from neo4j import GraphDatabase
from pydantic import BaseModel

from graph_review.agents import build_graph
from graph_review.llm import Review

from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="GraphReview")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)
class ReviewRequest(BaseModel):
    use_graph: bool = True
    use_vectors: bool = True


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/review", response_model=Review)
def review(request: ReviewRequest):
    diff = subprocess.run(
        ["git", "diff", "--", "shop/"], capture_output=True, text=True
    ).stdout
    if not diff:
        return Review(findings=[])
    result = build_graph().invoke({
        "diff": diff,
        "use_graph": request.use_graph,
        "use_vectors": request.use_vectors,
    })
    return result["final"]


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