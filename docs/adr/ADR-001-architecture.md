# ADR-001: LangGraph + FastMCP + Hybrid RAG Architecture

- **Status:** Accepted
- **Owner:** Iniyavan Mahendran (Portfolio Accelerator)

## Context
Enterprise legacy modernization engagements require deterministic sequencing, auditable tool invocations, blast-radius discovery across service dependencies, and a mandatory **Human-in-the-Loop (HITL)** sign-off before execution.

## Decision
1. Use **LangGraph `StateGraph`** instead of a linear chain so guardrails can short-circuit execution conditionally and each node records typed state + telemetry spans.
2. Expose repo/graph/doc lookups through **FastMCP**, allowing the exact same tools to serve both the web copilot and external IDE agents (Cursor / Claude Desktop / VS Code).
3. Use **NetworkX** for zero-infra Service Knowledge Graph blast-radius traversal and **BM25 + Vector RRF** hybrid search for grounding.
4. Keep enterprise cloud LLMs (**AWS Bedrock, Azure OpenAI, GCP Vertex**) behind a pluggable adapter interface while shipping live at **\$0** on free-tier providers + deterministic replay fallback.

## Trade-offs
- **Pros:** Auditable state transitions, zero vendor lock-in, \$0 operational cost, 100% deterministic CI tests.
- **Cons:** Default hashed-ngram embeddings have lower semantic recall than dense transformer embeddings; swap Qdrant + hosted/local embeddings when scaling to production enterprise corpora.
