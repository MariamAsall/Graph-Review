# Graph-Review
# GraphReview

A multi-agent code reviewer that builds a knowledge graph of your codebase
(Neo4j) and a vector index (Qdrant), then uses LangGraph agents to find bugs
that live outside the diff.

**Status:** in progress (Phase 0: setup)

## Research question
Does graph-based context improve bug detection over diff-only and
vector-only review, and what does it cost in tokens and latency?

## Planned architecture
PR diff -> parser and triage -> context agent (Neo4j + Qdrant)
-> reviewer agent -> verifier agent -> comments (API + React viewer)

## Stack
Python, LangGraph, Neo4j, Qdrant, Ollama (local models), FastAPI, React,
Docker, Kubernetes (kind), GitHub Actions, Terraform and AWS.
