from __future__ import annotations

import json
import os
import time
import uuid
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.core.llm_gateway import LLMGateway
from app.core.observability import RateLimiter, TraceStore
from app.data.enterprise_catalog import SCENARIOS
from app.knowledge_graph import ServiceKnowledgeGraph
from app.mcp_server import invoke_mcp_tool, list_mcp_tools
from app.workflow import build_modernization_graph

load_dotenv()

app = FastAPI(
    title="FDE Command Center — Multi-Agent Modernization Copilot",
    version="1.0.0",
    description="LangGraph + MCP + Hybrid RAG + NetworkX Knowledge Graph + HITL Guardrails",
)

origins = [o.strip() for o in os.getenv("ALLOWED_ORIGINS", "*").split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins if origins else ["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

gateway = LLMGateway()
traces = TraceStore()
rate_limiter = RateLimiter(limit_per_min=int(os.getenv("RATE_LIMIT_PER_MIN", "30")))
kg = ServiceKnowledgeGraph()
graph = build_modernization_graph(gateway, traces)


class RunRequest(BaseModel):
    scenario_id: str = "java21-payments"
    title: str | None = None
    root_service: str | None = None
    requirement_text: str | None = Field(default=None, max_length=6000)
    pr_diff: str | None = Field(default=None, max_length=12000)
    provider: str = "auto"


class ApprovalRequest(BaseModel):
    decision: str = Field(pattern="^(approved|rejected|changes_requested)$")
    note: str = Field(default="", max_length=1000)


class McpCallRequest(BaseModel):
    name: str
    arguments: dict[str, Any] = Field(default_factory=dict)


def _client_key(request: Request) -> str:
    return request.client.host if request.client else "anonymous"


def _resolve_input(req: RunRequest) -> dict[str, Any]:
    base = next((s for s in SCENARIOS if s["id"] == req.scenario_id), SCENARIOS[0])
    return {
        "scenario_id": base["id"],
        "title": req.title or base["title"],
        "root_service": req.root_service or base["root_service"],
        "requirement_raw": req.requirement_text if req.requirement_text is not None else base["requirement_text"],
        "pr_diff_raw": req.pr_diff if req.pr_diff is not None else base["pr_diff"],
    }


@app.get("/api/health")
def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "service": "fde-command-center",
        "framework": "LangGraph + FastMCP + NetworkX + Hybrid RAG",
        "providers": gateway.available_providers(),
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }


@app.get("/api/scenarios")
def list_scenarios() -> dict[str, Any]:
    return {"scenarios": SCENARIOS}


@app.get("/api/graph")
def get_graph(highlighted: str = "") -> dict[str, Any]:
    ids = {x.strip() for x in highlighted.split(",") if x.strip()}
    return kg.to_payload(highlighted=ids)


@app.get("/api/mcp/tools")
def get_mcp_tools() -> dict[str, Any]:
    return {"protocol": "Model Context Protocol (FastMCP)", "tools": list_mcp_tools()}


@app.post("/api/mcp/call")
def call_mcp_tool(req: McpCallRequest, request: Request) -> dict[str, Any]:
    if not rate_limiter.allow(_client_key(request)):
        raise HTTPException(status_code=429, detail="Rate limit exceeded. Try again in a minute.")
    try:
        result = invoke_mcp_tool(req.name, req.arguments)
        return {"tool": req.name, "arguments": req.arguments, "result": result}
    except (ValueError, TypeError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/runs")
async def create_run(
    req: RunRequest,
    request: Request,
    x_byo_api_key: str | None = Header(default=None),
) -> dict[str, Any]:
    if not rate_limiter.allow(_client_key(request)):
        raise HTTPException(status_code=429, detail="Rate limit exceeded.")
    data = _resolve_input(req)
    run_id = f"run-{uuid.uuid4().hex[:8]}"
    trace_id = f"tr-{uuid.uuid4().hex[:10]}"
    initial = {
        "run_id": run_id,
        "trace_id": trace_id,
        **data,
        "provider_requested": req.provider,
        "byo_key": x_byo_api_key,
        "events": [],
    }
    final_state = await graph.ainvoke(initial)
    status = "blocked" if final_state.get("blocked") else "pending_approval"
    provider_used = final_state.get("provider_used", "deterministic")
    # Never persist BYO keys
    final_state.pop("byo_key", None)
    traces.save_run(run_id, data["scenario_id"], data["title"], status, provider_used, dict(final_state))
    return {"run_id": run_id, "trace_id": trace_id, "status": status, "result": dict(final_state)}


@app.post("/api/runs/stream")
async def stream_run(
    req: RunRequest,
    request: Request,
    x_byo_api_key: str | None = Header(default=None),
) -> StreamingResponse:
    if not rate_limiter.allow(_client_key(request)):
        raise HTTPException(status_code=429, detail="Rate limit exceeded.")
    data = _resolve_input(req)
    run_id = f"run-{uuid.uuid4().hex[:8]}"
    trace_id = f"tr-{uuid.uuid4().hex[:10]}"

    async def event_gen():
        state: dict[str, Any] = {
            "run_id": run_id,
            "trace_id": trace_id,
            **data,
            "provider_requested": req.provider,
            "byo_key": x_byo_api_key,
            "events": [],
        }
        yield f"data: {json.dumps({'type': 'start', 'run_id': run_id, 'trace_id': trace_id})}\n\n"
        async for update in graph.astream(state):
            for node_name, patch in update.items():
                if isinstance(patch, dict):
                    state.update(patch)
                yield f"data: {json.dumps({'type': 'node', 'node': node_name, 'event': (patch.get('events') or [{}])[-1] if isinstance(patch, dict) else {}})}\n\n"
        status = "blocked" if state.get("blocked") else "pending_approval"
        state.pop("byo_key", None)
        traces.save_run(run_id, data["scenario_id"], data["title"], status, state.get("provider_used", "deterministic"), state)
        yield f"data: {json.dumps({'type': 'done', 'run_id': run_id, 'trace_id': trace_id, 'status': status, 'result': state})}\n\n"

    return StreamingResponse(event_gen(), media_type="text/event-stream")


@app.get("/api/runs")
def list_runs() -> dict[str, Any]:
    return {"runs": traces.list_runs(limit=20)}


@app.get("/api/runs/{run_id}")
def get_run(run_id: str) -> dict[str, Any]:
    rec = traces.get_run(run_id)
    if not rec:
        raise HTTPException(status_code=404, detail="Run not found")
    return rec


@app.post("/api/runs/{run_id}/approve")
def approve_run(run_id: str, req: ApprovalRequest) -> dict[str, Any]:
    rec = traces.get_run(run_id)
    if not rec:
        raise HTTPException(status_code=404, detail="Run not found")
    payload = rec["payload"]
    payload["approval_status"] = req.decision
    payload["approval_note"] = req.note
    payload.setdefault("events", []).append(
        {
            "node": "HumanApprovalGate",
            "status": req.decision,
            "latency_ms": 0,
            "summary": f"Architect decision: {req.decision.upper()}{(' — ' + req.note) if req.note else ''}",
        }
    )
    traces.record_span(
        payload.get("trace_id", run_id),
        "human_approval_gate",
        req.decision,
        0,
        {"decision": req.decision, "note": req.note},
    )
    traces.save_run(run_id, rec["scenario_id"], rec["title"], req.decision, rec["provider"], payload)
    return {"run_id": run_id, "status": req.decision, "result": payload}


@app.get("/api/traces/{trace_id}")
def get_trace(trace_id: str) -> dict[str, Any]:
    return {"trace_id": trace_id, "spans": traces.get_trace(trace_id)}


# Serve built React frontend in single-container production deployments (HF Spaces / Docker / Render)
_STATIC_DIR = Path(__file__).resolve().parent.parent.parent / "frontend" / "dist"
if _STATIC_DIR.exists():
    assets = _STATIC_DIR / "assets"
    if assets.exists():
        app.mount("/assets", StaticFiles(directory=str(assets)), name="assets")

    @app.get("/{full_path:path}")
    def serve_spa(full_path: str):
        candidate = _STATIC_DIR / full_path
        if full_path and candidate.exists() and candidate.is_file():
            return FileResponse(str(candidate))
        return FileResponse(str(_STATIC_DIR / "index.html"))
