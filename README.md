---
title: FDE Command Center
emoji: 🛠️
colorFrom: blue
colorTo: indigo
sdk: docker
app_port: 7860
pinned: false
---

# FDE Command Center — Multi-Agent SDLC & Legacy Modernization Copilot

Production-grade **AI Studio Accelerator** built with **LangGraph**, **FastMCP (Model Context Protocol)**, **Hybrid RAG (BM25 + Vector RRF)**, **NetworkX Service Knowledge Graph**, **Python/FastAPI**, and **React/TypeScript**.

> Runs at **\$0** on free-tier infrastructure (Hugging Face Spaces Docker SDK / Vercel / Render + Gemini, Groq, or OpenRouter free APIs) and works immediately out of the box in **Deterministic Replay Mode** with zero API keys.

## Key Capabilities

- **LangGraph Stateful Workflow (`backend/app/workflow.py`)** — 6-node streaming pipeline (`GuardrailIntake` → `RequirementAnalyst` → `ImpactGraphExplorer` → `ModernizationArchitect` → `CodeReviewVerifier` → `EvalSafetyGate` + Human-in-the-Loop Architect Approval).
- **Real MCP Server (`backend/app/mcp_server.py`)** — exposes `list_services`, `get_service_dependencies`, `search_requirements`, `get_pr_diff`, and `list_runbooks` over **both** HTTP (`/api/mcp/*`) and **stdio** (`python -m app.mcp_server` for Cursor / Claude Desktop / VS Code).
- **Service Knowledge Graph + Hybrid RAG (`backend/app/knowledge_graph.py`)** — computes upstream/downstream blast radius (≤2 hops) with NetworkX and retrieves requirements/runbooks using Reciprocal Rank Fusion (BM25 + Vector cosine).
- **Guardrails & Responsible AI (`backend/app/core/guardrails.py`)** — pre-LLM PII redaction (email, phone, PAN, SSN, card, API keys) + prompt-injection blocker so free-tier endpoints never receive sensitive secrets.
- **Enterprise Cloud Portability** — includes `BedrockAdapterBlueprint` and offline `infra/terraform/aws-bedrock-blueprint/` (clearly documented as a blueprint; not live-deployed to AWS).

## Quickstart (Local)

```bash
# Backend
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload --port 7860

# Frontend (in another terminal)
cd frontend
npm install
npm run dev
```

## Run Tests & Eval Gate

```bash
pytest backend/tests -v
python evals/run_eval.py
```
