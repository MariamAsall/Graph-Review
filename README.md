---
title: GraphReview
emoji: 🔍
colorFrom: blue
colorTo: red
sdk: gradio
sdk_version: 6.33.1
app_file: app.py
pinned: false
---

# GraphReview

![CI](https://github.com/MariamAsall/Graph-Review/actions/workflows/ci.yml/badge.svg)

**GraphRAG code review: who else breaks when this changes?**

GraphReview reviews a code change the way a senior engineer would. It doesn't stop at the lines that changed: it follows the **call graph** to find every function that depends on the change, pulls in **similar code** with vector search, and lets a team of **LLM agents** decide what actually broke.

- **Live dashboard:** https://graph-review.vercel.app
- **Live demo (Hugging Face):** https://huggingface.co/spaces/mariam010/graphreview-api
- **REST API docs:** https://mariam010-graphreview-api.hf.space/v1/docs

<img width="950" height="795" alt="image" src="https://github.com/user-attachments/assets/6c119932-d27d-473e-bd45-9643929cf9a2" />


*The live dashboard: one changed line in `apply_discount`, seven affected functions found through the call graph.*

---

## Why

A normal LLM reviewer sees only the diff. If you change `apply_discount`, the diff looks harmless, but `total`, `checkout`, `loyalty_points` and `handle_order` all call it and silently start returning wrong numbers. GraphReview finds those hidden victims.

| Change | Diff-only review finds | GraphReview finds |
|---|---|---|
| `percent / 100` to `percent / 10` in `apply_discount` | `apply_discount` | `apply_discount`, `total`, `bulk_price`, `quote_bulk`, `checkout`, `loyalty_points`, `handle_order` |

## Results

Benchmark: 8 planted changes (6 real bugs, 2 safe refactors) in a 23-function shop codebase. Each mode is scored on which functions it flags compared with the true list of affected functions. Model: `openai/gpt-oss-20b` on Groq. Runs are tracked in MLflow.

| Mode | Context given to the LLM | Precision | Recall | F1 |
|---|---|---|---|---|
| diff_only | the diff | 1.00 | 0.23 | 0.38 |
| vector | diff + similar code (Qdrant) | 1.00 | 0.42 | 0.59 |
| graph | diff + callers (Neo4j) | 1.00 | 0.92 | 0.96 |
| **graph + vector** | diff + callers + similar code | **1.00** | **0.96** | **0.98** |

Graph context lifts recall from 0.23 to 0.96 with no loss in precision.

## How it works

```mermaid
flowchart LR
    A[Python code] -->|AST parser| B[(Neo4j<br/>call graph)]
    A -->|fastembed| C[(Qdrant<br/>code vectors)]
    D[git diff] --> E[Context agent]
    B -->|callers up to 5 hops| E
    C -->|similar functions| E
    E --> F[Reviewer agent]
    F --> G[Verifier agent]
    G --> H[Findings JSON]
    H --> I[FastAPI]
    I --> J[React dashboard]
    I --> K[Gradio demo]
```

1. **Index.** `ast` parses every function and every call. Functions become `Function` nodes and calls become `CALLS` edges in Neo4j. Each function's code is embedded with `BAAI/bge-small-en-v1.5` and stored in Qdrant.
2. **Find the change.** `git diff -U0` gives the changed lines, which are mapped back to the functions that contain them.
3. **Retrieve context (GraphRAG).** A Cypher query `MATCH (c)-[:CALLS*1..5]->(f)` finds every direct and indirect caller. Qdrant adds functions with similar code.
4. **Review with agents (LangGraph).** A context agent builds the prompt, a reviewer agent drafts findings, and a verifier agent checks them. Output is validated with Pydantic and retried if the model returns bad JSON.
5. **Serve.** FastAPI exposes the review, the graph and the benchmark cases. A React dashboard draws the call graph and highlights affected functions.

## PR review bot

Every pull request that touches `shop/` is reviewed automatically. A GitHub Actions workflow starts a temporary Neo4j service container, indexes the PR's code, runs the agents on the diff against `main`, and posts the findings as a comment.

<img width="631" height="322" alt="image" src="https://github.com/user-attachments/assets/0d055ed5-af80-4e52-9a2a-0b5c770ed9d3" />


## Tech stack

| Area | Tools |
|---|---|
| LLM | Groq API (`gpt-oss-120b` / `gpt-oss-20b`), JSON mode, Pydantic validation |
| GraphRAG | Neo4j (Cypher, AuraDB in the cloud), Python `ast` |
| Vector search | Qdrant, fastembed (`bge-small-en-v1.5`) |
| Agents | LangGraph (context, reviewer and verifier agents) |
| Evaluation | Custom benchmark, precision / recall / F1, ablation study, MLflow tracking |
| Backend | FastAPI, uvicorn, CLI (`graphreview index / review / benchmark`) |
| Frontend | React + Vite (dashboard), Gradio (hosted demo) |
| DevOps | Docker, uv, GitHub Actions (CI tests + PR bot), Vercel, Hugging Face Spaces, Neo4j Aura |

## Project structure

```
Graph-Review/
├── src/graph_review/
│   ├── graph_loader.py   # parse code with ast, load functions and calls into Neo4j
│   ├── vectors.py        # embed functions into Qdrant (server or embedded mode)
│   ├── diff.py           # read git diff and map changed lines to functions
│   ├── context.py        # GraphRAG retrieval: callers from Neo4j + similar code from Qdrant
│   ├── llm.py            # Groq client, Pydantic schema, retries
│   ├── agents.py         # LangGraph pipeline: context, reviewer, verifier
│   ├── metrics.py        # precision / recall / F1
│   ├── benchmark.py      # run planted bugs in 4 modes, log to MLflow
│   ├── api.py            # FastAPI: /health /cases /review /graph
│   └── cli.py            # graphreview command
├── shop/                 # sample codebase (23 functions, 21 calls) used for the demo
├── benchmark/cases.json  # planted bugs with expected affected functions
├── web/                  # React dashboard
├── tests/                # pytest: metrics, AST parsing, benchmark data
├── .github/workflows/    # ci.yml (tests) and pr-review.yml (PR bot)
├── app.py                # Hugging Face Space entrypoint (FastAPI + Gradio)
├── Dockerfile            # container image for the API
└── pyproject.toml
```

## Run it locally

Requirements: Python 3.12, [uv](https://docs.astral.sh/uv/), Docker, Node.js, and a free [Groq API key](https://console.groq.com).

```bash
git clone https://github.com/MariamAsall/Graph-Review.git
cd Graph-Review
uv sync

# databases
docker run -d --name neo4j -p 7474:7474 -p 7687:7687 -e NEO4J_AUTH=neo4j/graphreview neo4j:5.26-community
docker run -d --name qdrant -p 6333:6333 qdrant/qdrant
```

Create a `.env` file (it is gitignored):

```
NEO4J_URI=bolt://localhost:7687
NEO4J_USER=neo4j
NEO4J_PASSWORD=graphreview
GROQ_API_KEY=your-groq-key
```

Then:

```bash
uv run --env-file .env graphreview index        # build the graph and the vectors
uv run --env-file .env graphreview review       # review your current git diff of shop/
uv run --env-file .env graphreview benchmark    # run the ablation benchmark
uv run --env-file .env uvicorn graph_review.api:app   # API on http://localhost:8000/docs

cd web && npm install && npm run dev            # dashboard on http://localhost:5173
```

Run the tests with `uv run pytest`.

See experiment results with `uv run mlflow ui --backend-store-uri sqlite:///mlflow.db`.

## API

| Method | Endpoint | What it does |
|---|---|---|
| GET | `/health` | health check |
| GET | `/cases` | list the planted benchmark changes |
| POST | `/review` | review a case (`{"case_id": "discount_div10", "use_graph": true, "use_vectors": true}`) or the current git diff |
| GET | `/graph` | nodes and edges of the call graph |

## Deployment

- **Graph:** Neo4j AuraDB Free (cloud).
- **Vectors:** Qdrant in embedded mode inside the app (`QDRANT_URL=qdrant_local`). Set `QDRANT_URL` to an `http` URL to use a Qdrant server instead.
- **Dashboard:** React + Vite on Vercel, calling the API through `VITE_API_URL` (CORS limited by `ALLOWED_ORIGINS`).
- **App:** Hugging Face Spaces. `app.py` indexes the code at startup, then serves the FastAPI routes plus a Gradio page.
- **Secrets** (`NEO4J_URI`, `NEO4J_USER`, `NEO4J_PASSWORD`, `GROQ_API_KEY`) are environment variables, never stored in the repo.
- A `Dockerfile` is included to run the API in any container platform.

## Roadmap

- [ ] Docker Compose for the full stack
- [ ] Kubernetes (minikube) manifests
- [x] GitHub Actions: tests, and a bot that comments GraphReview findings on pull requests
- [ ] Support more languages than Python
