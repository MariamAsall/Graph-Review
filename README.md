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

**An AI code reviewer that finds every function a change breaks, not only the lines you edited.**

GraphReview combines a **call graph** (Neo4j), **vector search** (Qdrant) and a team of **LLM agents** (LangGraph) to answer one question: *who else breaks when this changes?*

| | Link |
|---|---|
| **Live dashboard** | https://graph-review.vercel.app |
| **Hugging Face demo** | https://huggingface.co/spaces/mariam010/graphreview-api |
| **API docs** | https://mariam010-graphreview-api.hf.space/v1/docs |

> The demo runs on free hosting. If it has been idle, give it a minute to wake up.

<img width="950" alt="GraphReview dashboard showing seven affected functions highlighted in the call graph" src="https://github.com/user-attachments/assets/6c119932-d27d-473e-bd45-9643929cf9a2" />

*The live dashboard. One changed line in `apply_discount`, seven affected functions found through the call graph.*

## Contents

- [What is GraphReview?](#what-is-graphreview)
- [Try the demo](#try-the-demo)
- [Results](#results)
- [How it works](#how-it-works)
- [PR review bot](#pr-review-bot)
- [Tech stack](#tech-stack)
- [Run it locally](#run-it-locally)
- [API](#api)
- [Project structure](#project-structure)
- [Deployment](#deployment)
- [Limitations](#limitations)
- [Roadmap](#roadmap)

## What is GraphReview?

A normal LLM reviewer sees only the diff. Take this one-line change:

```diff
# shop/pricing.py, inside apply_discount()
- percent / 100
+ percent / 10
```

The bug is in one function, but other functions call it, and more functions call those. None of their code changed, yet they all start returning wrong numbers:

```mermaid
flowchart LR
    A[apply_discount<br/>changed line] --> B[total]
    A --> C[bulk_price]
    B --> D[checkout]
    B --> E[loyalty_points]
    C --> F[quote_bulk]
    D --> G[handle_order]
```

| Review type | Functions it flags |
|---|---|
| Diff only | `apply_discount` |
| **GraphReview** | `apply_discount`, `total`, `bulk_price`, `quote_bulk`, `checkout`, `loyalty_points`, `handle_order` |

**Main features**

- Finds direct and indirect callers of a changed function, up to 5 calls away
- Finds functions with similar code
- Reviews the change with one agent and checks the findings with a second one
- Shows the affected functions on an interactive call graph
- Comments on pull requests automatically
- Works on your own Python projects from the command line
- Measures its own accuracy on planted bugs and on real bugs from open-source projects

## Try the demo

1. Open https://graph-review.vercel.app.
2. Choose a planted change, such as `discount_div10`.
3. Click **Review this change**. Affected functions turn red in the graph, and each finding explains the problem.
4. Untick **Graph context (Neo4j)** and review again to compare the result without the call graph.

## Results

The benchmark has 8 planted changes (6 real bugs and 2 safe refactors) in a sample shop codebase with 23 functions and 22 calls. Each mode is scored by comparing the functions it flags with the functions that are really affected. These scores were measured with `openai/gpt-oss-20b` on Groq, using an earlier version of the prompts, and tracked in MLflow.

| Mode | Context given to the LLM | Precision | Recall | F1 |
|---|---|---|---|---|
| diff only | the diff | 1.00 | 0.23 | 0.38 |
| vector | diff + similar code (Qdrant) | 1.00 | 0.42 | 0.59 |
| graph | diff + callers (Neo4j) | 1.00 | 0.92 | 0.96 |
| **graph + vector** | diff + callers + similar code | **1.00** | **0.96** | **0.98** |

**Adding graph and vector context raises recall from 0.23 to 0.96 with no loss in precision.** Most of that gain comes from the call graph.

### Real bugs

The second benchmark uses 27 real bugs from 8 open-source projects (black, cookiecutter, httpie, luigi, sanic, scrapy, tornado and tqdm), taken from the [BugsInPy](https://github.com/soarsmu/BugsInPy) dataset. Each case puts a fixed bug back into the project and asks GraphReview what the change breaks.

- **Expected answers are recorded, not written by hand.** The project's own failing test was run, and every project function between the test and the bug counts as affected.
- **How the bugs were chosen:** of 138 bugs tried, 112 could be reproduced. 57 of those had at least 2 affected functions, at most 3 changed functions and a diff under 4,000 characters. The benchmark uses the first 5 of these, or fewer, from each project.

Results on 24 of the 27 bugs, from 7 projects, with `openai/gpt-oss-120b` on Groq:

| Mode | Bug found | Recall | Confirmed | Functions reported per bug |
|---|---|---|---|---|
| diff only | 0.92 | 0.28 | 1.00 | 1.2 |
| **graph + vector** | 0.92 | **0.43** | 0.79 | 2.6 |

**On real bugs, graph and vector context raises recall from 0.28 to 0.43.** It helps find what else a change breaks, but it doesn't find the bug itself more often, and fewer of the reported functions are confirmed by tests. The other 3 bugs (tornado-7, tqdm-4 and tqdm-5) were not scored because the free LLM quota ran out.

| Score | Meaning |
|---|---|
| bug found | how often the changed function with the bug was reported |
| recall | how many of the affected functions were found |
| confirmed | how many reported functions really depend on the bug, according to the project's tests. Tests don't cover everything, so the true value can be higher |

```bash
uv run --env-file .env graphreview benchmark-real
```

It downloads the projects into `.benchmark/`, saves every answer in `benchmark/real_results.json`, and continues where it stopped if the free LLM quota runs out.

## How it works

```mermaid
flowchart LR
    A[Python code] -->|AST parser| B[(Neo4j<br/>call graph)]
    A -->|embeddings| C[(Qdrant<br/>code vectors)]
    D[git diff] --> E[Context agent]
    B -->|callers| E
    C -->|similar code| E
    E --> F[Reviewer agent]
    F --> G[Verifier agent]
    G --> H[Findings]
    H --> I[Dashboard, API<br/>and PR comment]
```

1. **Index the code.** Python's `ast` module finds every function and works out which function each call refers to, using imports, classes, inheritance and type hints. Neo4j stores them as `Function` nodes joined by `CALLS` edges. Each function is also embedded with `BAAI/bge-small-en-v1.5` and stored in Qdrant.
2. **Find what changed.** Changed lines from `git diff` are matched to the functions that contain them.
3. **Collect context (GraphRAG).** This Cypher query finds every direct and indirect caller, and Qdrant adds similar functions:
   ```cypher
   MATCH (c:Function)-[:CALLS*1..5]->(f:Function {name: $name})
   RETURN DISTINCT c.name AS name
   ```
4. **Review with agents (LangGraph).** Three steps run in order:
   - **Context agent:** collects the related code. It doesn't call the LLM.
   - **Reviewer agent:** drafts the list of findings.
   - **Verifier agent:** removes guesses, duplicates and findings that contradict the code.
5. **Return the findings.** Pydantic validates the LLM's JSON, and the request is retried if the format is wrong. Each finding has a function name, a problem and a severity.

## PR review bot

Every pull request that changes `shop/` is reviewed automatically. GitHub Actions starts a temporary Neo4j, indexes the code in the pull request, runs the agents on the diff and posts the findings as a comment.

<img width="631" alt="GraphReview findings posted as a comment on a pull request" src="https://github.com/user-attachments/assets/0d055ed5-af80-4e52-9a2a-0b5c770ed9d3" />

*The bot's comment on a pull request with the discount bug.*

## Tech stack

| Area | Tools | Used for |
|---|---|---|
| Language | Python 3.12, JavaScript | Backend and dashboard |
| LLM | Groq API (`gpt-oss-120b`), Pydantic | Reviewing code and validating the output |
| Agents | LangGraph | Context, reviewer and verifier pipeline |
| Graph database | Neo4j, Cypher | Storing and searching the call graph |
| Vector database | Qdrant, fastembed | Finding similar code |
| Code parsing | Python `ast` | Extracting functions and calls |
| Backend | FastAPI, uvicorn | REST API |
| Frontend | React, Vite, Gradio | Dashboard and Hugging Face demo |
| Evaluation | MLflow, precision / recall / F1 | Benchmark and experiment tracking |
| Testing and CI | pytest, GitHub Actions | Tests on every push, and the PR bot |
| Packaging | uv, Docker, Docker Compose | Dependencies and the local stack |
| Hosting | Vercel, Hugging Face Spaces, Neo4j AuraDB | The live demo |

## Run it locally

You need Docker, Node.js and a free [Groq API key](https://console.groq.com).

### Option 1: Docker Compose

```bash
git clone https://github.com/MariamAsall/Graph-Review.git
cd Graph-Review
echo "GROQ_API_KEY=your-groq-key" > .env
docker compose up --build
```

This starts Neo4j, Qdrant and the API, and indexes the sample code. Then start the dashboard in a second terminal:

```bash
cd web
npm install
npm run dev
```

| Service | Address |
|---|---|
| Dashboard | http://localhost:5173 |
| API docs | http://localhost:8000/docs |
| Neo4j browser | http://localhost:7474 (login `neo4j` / `graphreview`) |

### Option 2: Python and uv

This option also needs Python 3.12 and [uv](https://docs.astral.sh/uv/). Use it to run the command line tool, the benchmark or the tests.

```bash
git clone https://github.com/MariamAsall/Graph-Review.git
cd Graph-Review
uv sync
docker compose up -d neo4j qdrant
```

Create a `.env` file. Git ignores it, so your key stays private:

```
NEO4J_URI=bolt://localhost:7687
NEO4J_USER=neo4j
NEO4J_PASSWORD=graphreview
GROQ_API_KEY=your-groq-key
```

| Task | Command |
|---|---|
| Index the code (run this first) | `uv run --env-file .env graphreview index` |
| Review your uncommitted changes in `shop/` | `uv run --env-file .env graphreview review` |
| Start the API | `uv run --env-file .env uvicorn graph_review.api:app` |
| Run the benchmark | `uv run --env-file .env graphreview benchmark` |
| Run the real-bug benchmark | `uv run --env-file .env graphreview benchmark-real` |
| See benchmark runs in MLflow | `uv run mlflow ui --backend-store-uri sqlite:///mlflow.db` |
| Run the tests | `uv run pytest` |

### Review your own project

Index a Python project that uses git, change some code, then review the change:

```bash
uv run --env-file .env graphreview index --repo ~/my-project --source src
uv run --env-file .env graphreview review --repo ~/my-project --source src
```

- `--repo` is the project's git folder, and `--source` is the folder inside it that holds the code. Leave `--source` out to read the whole project.
- Add `--base main` to `review` to compare with a branch instead of your last commit.
- Index again after the code changes. Each index replaces the previous one, so run `graphreview index` without options to go back to the sample shop.
- Test, docs and virtual environment folders are skipped.
- Changed code and related code are sent to Groq, so use it only on code you are allowed to share.

## API

| Method | Endpoint | What it does |
|---|---|---|
| GET | `/health` | Checks that the API is running |
| GET | `/cases` | Lists the planted changes |
| GET | `/graph` | Returns the call graph |
| POST | `/review` | Reviews a planted change |

Example with the API running locally:

```bash
curl -X POST http://localhost:8000/review \
  -H "Content-Type: application/json" \
  -d '{"case_id": "discount_div10", "use_graph": true, "use_vectors": true}'
```

Example response, shortened to one finding:

```json
{
  "findings": [
    {
      "function": "apply_discount",
      "problem": "Discount calculation uses percent/10 instead of percent/100, applying a ten-fold larger discount",
      "severity": "high"
    }
  ]
}
```

On the hosted demo, the same endpoints are under `/v1`.

## Project structure

```
Graph-Review/
├── src/graph_review/
│   ├── code_parser.py    # find functions and resolve calls in any project
│   ├── graph_loader.py   # load functions and calls into Neo4j
│   ├── graph_store.py    # read the call graph (Neo4j, or in memory for the demo)
│   ├── vectors.py        # embed functions into Qdrant
│   ├── diff.py           # map changed lines to functions
│   ├── context.py        # collect callers and similar code
│   ├── llm.py            # Groq client and output validation
│   ├── agents.py         # LangGraph pipeline
│   ├── benchmark.py      # run the planted changes in 4 modes
│   ├── real_benchmark.py # run the real bugs from BugsInPy
│   ├── metrics.py        # precision, recall and F1
│   ├── api.py            # FastAPI app
│   └── cli.py            # graphreview command
├── shop/                 # sample codebase that gets reviewed
├── benchmark/            # planted changes and real bugs, with expected results
├── web/                  # React dashboard
├── tests/                # pytest tests
├── learning/             # early scripts from learning the AST parser
├── .github/workflows/    # CI tests, PR review bot and demo check
├── app.py                # Hugging Face Space entry point
├── Dockerfile            # API image
├── docker-compose.yml    # Neo4j, Qdrant and the API
└── pyproject.toml
```

## Deployment

- **Dashboard:** hosted on Vercel. It finds the API through `VITE_API_URL`.
- **API and Gradio demo:** hosted on Hugging Face Spaces. The code is indexed when the Space starts.
- **Call graph:** stored in Neo4j AuraDB Free. That plan pauses unused databases, so if Neo4j can't be reached, the hosted demo builds the same graph in memory and keeps working.
- **Uptime:** a daily GitHub Actions job visits the demo and fails if it is down.
- **Vectors:** Qdrant runs inside the app, so no separate server is needed.
- **Secrets:** API keys and passwords are environment variables and are never stored in the repo.

## Limitations

- It reviews Python code only. The live demo and the PR bot use the sample `shop/` codebase.
- Python is dynamic, so some calls can't be found by reading the code, such as calls through decorators or callbacks.
- In large projects only the closest callers are sent to the LLM in full, to stay within the free quota.
- Both benchmarks are small (8 planted changes and 24 scored real bugs), so the scores show the effect of graph context and are not a general accuracy claim.
- On real projects the reviewer still misses more than half of the affected functions. Sometimes the graph finds the callers but the LLM doesn't report them.
- The demo uses a free LLM quota, so it can reach its daily limit.

## Roadmap

- [x] Benchmark with four context modes
- [x] Live dashboard and API
- [x] CI tests and PR review bot
- [x] Docker Compose for the local stack
- [x] Review any Python repository from the command line
- [x] Benchmark on real bugs from open-source projects
- [ ] Support more languages
- [ ] Kubernetes manifests
