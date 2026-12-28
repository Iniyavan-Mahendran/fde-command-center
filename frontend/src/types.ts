export interface Scenario {
  id: string
  title: string
  domain: string
  root_service: string
  requirement_id: string
  requirement_text: string
  pr_diff: string
}

export interface GraphNode {
  id: string
  label: string
  tier: string
  stack: string
  java: string
  risk: string
  impacted?: boolean
}

export interface GraphEdge {
  source: string
  target: string
  protocol: string
  impacted?: boolean
}

export interface RunEvent {
  node: string
  status: string
  latency_ms: number
  summary: string
}

export interface Finding {
  severity: 'critical' | 'high' | 'medium' | 'info'
  title: string
  recommendation: string
}

export interface McpTool {
  name: string
  description: string
  parameters: Record<string, string>
}

export interface TraceSpan {
  span_id: string
  trace_id: string
  name: string
  status: string
  latency_ms: number
  metadata: Record<string, unknown>
}

export interface RunResult {
  run_id: string
  trace_id: string
  scenario_id: string
  title: string
  blocked?: boolean
  block_reason?: string | null
  guardrail_report?: {
    blocked: boolean
    block_reason?: string | null
    pii_redactions: Array<{ type: string; preview: string; replacement: string }>
    injection_signals: string[]
    warnings: string[]
  }
  requirements_summary?: {
    objective: string
    acceptance_criteria: string[]
    nfr_controls: string[]
  }
  impact_analysis?: {
    root: string
    upstream: Array<{ id: string; label: string; hops: number; risk: string }>
    downstream: Array<{ id: string; label: string; hops: number; risk: string }>
    impacted_ids: string[]
  }
  mcp_calls?: Array<{ tool: string; args: Record<string, unknown>; result_summary: string }>
  retrieved_docs?: Array<{
    id: string
    title: string
    domain: string
    snippet: string
    bm25_score: number
    vector_score: number
    rrf_score: number
  }>
  modernization_plan?: string
  code_review_findings?: Finding[]
  eval_metrics?: {
    citation_grounding: number
    pii_redacted_count: number
    injection_blocked: boolean
    high_critical_findings: number
    readiness_status: string
  }
  approval_status?: string
  approval_note?: string
  provider_used?: string
  model_used?: string
  total_latency_ms?: number
  estimated_cost_usd?: number
  events?: RunEvent[]
}
