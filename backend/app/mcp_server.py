"""Real Model Context Protocol (MCP) Server for FDE Command Center.

Exposes enterprise modernization context as MCP tools:
  - list_services
  - get_service_dependencies
  - search_requirements
  - get_pr_diff
  - list_runbooks

Usage over stdio (for Claude Desktop / Cursor / VS Code MCP clients):
    python -m app.mcp_server
"""

from __future__ import annotations

from typing import Any

from app.data.enterprise_catalog import DOCUMENTS, SCENARIOS, SERVICES
from app.knowledge_graph import HybridRetriever, ServiceKnowledgeGraph

_kg = ServiceKnowledgeGraph()
_retriever = HybridRetriever()


def tool_list_services(tier: str = "") -> dict[str, Any]:
    items = SERVICES if not tier else [s for s in SERVICES if s["tier"] == tier.lower()]
    return {"count": len(items), "services": items}


def tool_get_service_dependencies(service_id: str, max_hops: int = 2) -> dict[str, Any]:
    return _kg.blast_radius(service_id, max_hops=max(1, min(max_hops, 4)))


def tool_search_requirements(query: str, top_k: int = 3) -> dict[str, Any]:
    hits = _retriever.search(query, top_k=max(1, min(top_k, 5)))
    return {"query": query, "results": hits}


def tool_get_pr_diff(scenario_id: str) -> dict[str, Any]:
    for sc in SCENARIOS:
        if sc["id"] == scenario_id:
            return {"scenario_id": sc["id"], "title": sc["title"], "pr_diff": sc["pr_diff"]}
    return {"error": f"Scenario '{scenario_id}' not found"}


def tool_list_runbooks(topic: str = "") -> dict[str, Any]:
    rbs = [d for d in DOCUMENTS if d["id"].startswith("RB-")]
    if topic:
        t = topic.lower()
        rbs = [d for d in rbs if t in d["title"].lower() or t in d["content"].lower() or t in d["domain"].lower()]
    return {"count": len(rbs), "runbooks": rbs}


TOOL_REGISTRY: dict[str, dict[str, Any]] = {
    "list_services": {
        "description": "List enterprise microservices, tech stacks, Java versions, and risk tiers.",
        "parameters": {"tier": "Optional filter: edge | core | integration | analytics | infra | data"},
        "fn": tool_list_services,
    },
    "get_service_dependencies": {
        "description": "Compute upstream & downstream blast radius from the NetworkX Service Knowledge Graph.",
        "parameters": {"service_id": "Service node ID (e.g. payment-svc)", "max_hops": "1-4 (default 2)"},
        "fn": tool_get_service_dependencies,
    },
    "search_requirements": {
        "description": "Hybrid BM25 + Vector RRF search over requirement docs and architecture runbooks.",
        "parameters": {"query": "Natural language query", "top_k": "1-5 (default 3)"},
        "fn": tool_search_requirements,
    },
    "get_pr_diff": {
        "description": "Retrieve the pull-request diff linked to a modernization scenario.",
        "parameters": {"scenario_id": "Scenario ID (java21-payments | websphere-react | ibmmq-banking)"},
        "fn": tool_get_pr_diff,
    },
    "list_runbooks": {
        "description": "List operational & Responsible AI runbooks filtered by topic.",
        "parameters": {"topic": "Optional keyword filter"},
        "fn": tool_list_runbooks,
    },
}


def list_mcp_tools() -> list[dict[str, Any]]:
    return [
        {"name": name, "description": spec["description"], "parameters": spec["parameters"]}
        for name, spec in TOOL_REGISTRY.items()
    ]


def invoke_mcp_tool(name: str, arguments: dict[str, Any] | None = None) -> dict[str, Any]:
    if name not in TOOL_REGISTRY:
        raise ValueError(f"Unknown MCP tool: {name}")
    fn = TOOL_REGISTRY[name]["fn"]
    return fn(**(arguments or {}))


def build_fastmcp_server() -> Any:
    try:
        from mcp.server.mcpserver import MCPServer  # mcp >= 2.0

        mcp = MCPServer("fde-command-center-mcp")
    except ImportError:
        from mcp.server.fastmcp import FastMCP  # mcp 1.x fallback

        mcp = FastMCP("fde-command-center-mcp")

    mcp.tool()(tool_list_services)
    mcp.tool()(tool_get_service_dependencies)
    mcp.tool()(tool_search_requirements)
    mcp.tool()(tool_get_pr_diff)
    mcp.tool()(tool_list_runbooks)
    return mcp


if __name__ == "__main__":
    server = build_fastmcp_server()
    server.run()
