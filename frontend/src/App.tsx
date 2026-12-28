import { useEffect, useState } from 'react'
import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  Download,
  GitPullRequest,
  Network,
  Play,
  ShieldCheck,
  Terminal,
  Wrench,
  XCircle,
} from 'lucide-react'
import { ServiceGraph } from './components/ServiceGraph'
import type { GraphEdge, GraphNode, McpTool, RunEvent, RunResult, Scenario, TraceSpan } from './types'

type Tab = 'overview' | 'graph' | 'diff' | 'mcp' | 'traces'

const SEVERITY_STYLE: Record<string, string> = {
  critical: 'border-rose-500/40 bg-rose-500/10 text-rose-300',
  high: 'border-amber-500/40 bg-amber-500/10 text-amber-300',
  medium: 'border-sky-500/40 bg-sky-500/10 text-sky-300',
  info: 'border-emerald-500/40 bg-emerald-500/10 text-emerald-300',
}

export default function App() {
  const [scenarios, setScenarios] = useState<Scenario[]>([])
  const [selectedId, setSelectedId] = useState('java21-payments')
  const [requirementText, setRequirementText] = useState('')
  const [prDiff, setPrDiff] = useState('')
  const [provider, setProvider] = useState('auto')
  const [byoKey, setByoKey] = useState('')
  const [health, setHealth] = useState<{ providers?: Record<string, unknown> } | null>(null)

  const [graphNodes, setGraphNodes] = useState<GraphNode[]>([])
  const [graphEdges, setGraphEdges] = useState<GraphEdge[]>([])
  const [mcpTools, setMcpTools] = useState<McpTool[]>([])
  const [selectedTool, setSelectedTool] = useState('get_service_dependencies')
  const [toolArgs, setToolArgs] = useState('{"service_id":"payment-svc","max_hops":2}')
  const [toolOutput, setToolOutput] = useState<string>('')

  const [tab, setTab] = useState<Tab>('overview')
  const [running, setRunning] = useState(false)
  const [liveEvents, setLiveEvents] = useState<RunEvent[]>([])
  const [result, setResult] = useState<RunResult | null>(null)
  const [spans, setSpans] = useState<TraceSpan[]>([])
  const [approvalNote, setApprovalNote] = useState('')
  const [error, setError] = useState('')

  const activeScenario = scenarios.find((s) => s.id === selectedId)

  useEffect(() => {
    Promise.all([
      fetch('/api/health').then((r) => r.json()),
      fetch('/api/scenarios').then((r) => r.json()),
      fetch('/api/graph').then((r) => r.json()),
      fetch('/api/mcp/tools').then((r) => r.json()),
    ])
      .then(([h, sc, g, m]) => {
        setHealth(h)
        setScenarios(sc.scenarios || [])
        if (sc.scenarios?.length) {
          setSelectedId(sc.scenarios[0].id)
          setRequirementText(sc.scenarios[0].requirement_text)
          setPrDiff(sc.scenarios[0].pr_diff)
        }
        setGraphNodes(g.nodes || [])
        setGraphEdges(g.edges || [])
        setMcpTools(m.tools || [])
      })
      .catch(() => setError('Unable to reach backend API. Verify server is running on port 7860.'))
  }, [])

  function pickScenario(id: string) {
    setSelectedId(id)
    const sc = scenarios.find((s) => s.id === id)
    if (sc) {
      setRequirementText(sc.requirement_text)
      setPrDiff(sc.pr_diff)
    }
  }

  async function refreshGraph(highlighted: string[]) {
    const qs = highlighted.length ? `?highlighted=${encodeURIComponent(highlighted.join(','))}` : ''
    const g = await fetch(`/api/graph${qs}`).then((r) => r.json())
    setGraphNodes(g.nodes || [])
    setGraphEdges(g.edges || [])
  }

  async function runCopilot() {
    setError('')
    setRunning(true)
    setLiveEvents([])
    setResult(null)
    setSpans([])
    setTab('overview')
    try {
      const headers: Record<string, string> = { 'Content-Type': 'application/json' }
      if (byoKey.trim()) headers['X-BYO-API-Key'] = byoKey.trim()
      const resp = await fetch('/api/runs/stream', {
        method: 'POST',
        headers,
        body: JSON.stringify({
          scenario_id: selectedId,
          requirement_text: requirementText,
          pr_diff: prDiff,
          provider,
        }),
      })
      if (!resp.ok || !resp.body) {
        throw new Error(`Request failed (${resp.status})`)
      }
      const reader = resp.body.getReader()
      const decoder = new TextDecoder()
      let buffer = ''
      while (true) {
        const { done, value } = await reader.read()
        if (done) break
        buffer += decoder.decode(value, { stream: true })
        const parts = buffer.split('\n\n')
        buffer = parts.pop() || ''
        for (const chunk of parts) {
          const line = chunk.trim()
          if (!line.startsWith('data:')) continue
          const payload = JSON.parse(line.slice(5).trim())
          if (payload.type === 'node' && payload.event?.node) {
            setLiveEvents((prev) => [...prev, payload.event])
          } else if (payload.type === 'done') {
            const r: RunResult = payload.result
            setResult(r)
            if (r.impact_analysis?.impacted_ids?.length) {
              await refreshGraph(r.impact_analysis.impacted_ids)
            }
            const tr = await fetch(`/api/traces/${r.trace_id}`).then((x) => x.json())
            setSpans(tr.spans || [])
          }
        }
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Execution error')
    } finally {
      setRunning(false)
    }
  }

  async function submitDecision(decision: 'approved' | 'changes_requested' | 'rejected') {
    if (!result) return
    const resp = await fetch(`/api/runs/${result.run_id}/approve`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ decision, note: approvalNote }),
    }).then((r) => r.json())
    setResult(resp.result)
    setLiveEvents(resp.result.events || [])
    const tr = await fetch(`/api/traces/${result.trace_id}`).then((x) => x.json())
    setSpans(tr.spans || [])
    setApprovalNote('')
  }

  async function invokeMcp() {
    setError('')
    try {
      const parsed = JSON.parse(toolArgs || '{}')
      const res = await fetch('/api/mcp/call', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ name: selectedTool, arguments: parsed }),
      }).then((r) => r.json())
      setToolOutput(JSON.stringify(res, null, 2))
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Invalid JSON arguments')
    }
  }

  function downloadPlan() {
    if (!result) return
    const md = [
      `# ${result.title}`,
      `- Run ID: \`${result.run_id}\``,
      `- Trace ID: \`${result.trace_id}\``,
      `- Provider / Model: \`${result.provider_used}\` / \`${result.model_used}\``,
      `- Approval Status: **${result.approval_status}**`,
      '',
      '## Modernization Plan',
      result.modernization_plan || 'N/A',
      '',
      '## PR Code Review Findings',
      ...(result.code_review_findings || []).map((f) => `- **[${f.severity.toUpperCase()}] ${f.title}**: ${f.recommendation}`),
    ].join('\n')
    const blob = new Blob([md], { type: 'text/markdown' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `${result.scenario_id}-modernization-plan.md`
    a.click()
    URL.revokeObjectURL(url)
  }

  const liveProviders = health?.providers
    ? Object.entries(health.providers)
        .filter(([k, v]) => k !== 'blueprints' && v === true)
        .map(([k]) => k)
    : []

  return (
    <div className="min-h-screen bg-[#070b14] text-slate-100">
      <header className="sticky top-0 z-20 border-b border-slate-800/80 bg-[#070b14]/95 backdrop-blur">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3 px-4 py-3">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-sky-500/15 text-sky-400 border border-sky-500/30">
              <Network className="h-5 w-5" />
            </div>
            <div>
              <h1 className="text-sm font-semibold tracking-tight text-white">FDE Command Center</h1>
              <p className="text-[11px] text-slate-400">LangGraph Multi-Agent · FastMCP Server · Hybrid RAG · Service Knowledge Graph</p>
            </div>
          </div>
          <div className="flex items-center gap-2 text-[11px]">
            <span className="rounded-full border border-emerald-500/30 bg-emerald-500/10 px-2.5 py-1 text-emerald-300">
              $0 Stack · Active: {liveProviders.length ? liveProviders.join(', ') : 'deterministic'}
            </span>
            <span className="rounded-full border border-slate-700 bg-slate-900 px-2.5 py-1 text-slate-300">
              Bedrock/Azure: Blueprint Adapter
            </span>
          </div>
        </div>
      </header>

      <main className="mx-auto grid max-w-7xl grid-cols-1 gap-5 px-4 py-5 lg:grid-cols-12">
        {/* Left Control Rail */}
        <section className="space-y-4 lg:col-span-4">
          <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-4">
            <h2 className="mb-3 text-xs font-semibold uppercase tracking-wider text-slate-400">1. Client Modernization Scenario</h2>
            <div className="space-y-2">
              {scenarios.map((s) => (
                <button
                  key={s.id}
                  onClick={() => pickScenario(s.id)}
                  className={`w-full rounded-lg border p-2.5 text-left transition ${
                    selectedId === s.id
                      ? 'border-sky-500/60 bg-sky-500/10'
                      : 'border-slate-800 bg-slate-950/60 hover:border-slate-700'
                  }`}
                >
                  <div className="text-xs font-medium text-slate-100">{s.title}</div>
                  <div className="mt-0.5 text-[11px] text-slate-400">{s.domain} · root: <span className="font-mono text-sky-400">{s.root_service}</span></div>
                </button>
              ))}
            </div>

            <div className="mt-4 space-y-3">
              <div>
                <label className="mb-1 block text-[11px] font-medium text-slate-400">Requirement / BRD Excerpt</label>
                <textarea
                  value={requirementText}
                  onChange={(e) => setRequirementText(e.target.value)}
                  rows={4}
                  className="w-full rounded-lg border border-slate-800 bg-slate-950 p-2.5 text-xs text-slate-200 focus:border-sky-500 focus:outline-none"
                />
              </div>
              <div>
                <label className="mb-1 block text-[11px] font-medium text-slate-400">Pull Request Diff (auto PII-redacted)</label>
                <textarea
                  value={prDiff}
                  onChange={(e) => setPrDiff(e.target.value)}
                  rows={6}
                  className="w-full rounded-lg border border-slate-800 bg-slate-950 p-2.5 font-mono text-[11px] text-slate-300 focus:border-sky-500 focus:outline-none"
                />
              </div>
              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className="mb-1 block text-[11px] font-medium text-slate-400">Provider</label>
                  <select
                    value={provider}
                    onChange={(e) => setProvider(e.target.value)}
                    className="w-full rounded-lg border border-slate-800 bg-slate-950 px-2 py-1.5 text-xs text-slate-200"
                  >
                    <option value="auto">Auto ($0 free chain)</option>
                    <option value="deterministic">Deterministic Replay</option>
                    <option value="gemini">Google Gemini (Free)</option>
                    <option value="groq">Groq (Open Weights)</option>
                    <option value="openrouter">OpenRouter (:free)</option>
                  </select>
                </div>
                <div>
                  <label className="mb-1 block text-[11px] font-medium text-slate-400">Optional BYO Key</label>
                  <input
                    type="password"
                    value={byoKey}
                    onChange={(e) => setByoKey(e.target.value)}
                    placeholder="Never stored"
                    className="w-full rounded-lg border border-slate-800 bg-slate-950 px-2 py-1.5 text-xs text-slate-200"
                  />
                </div>
              </div>
              <p className="text-[10px] text-amber-300/80">
                Responsible AI note: Avoid pasting real client secrets. Guardrails redact PII & block prompt injections before any external call.
              </p>
              <button
                onClick={runCopilot}
                disabled={running}
                className="flex w-full items-center justify-center gap-2 rounded-lg bg-sky-500 px-4 py-2.5 text-xs font-semibold text-slate-950 transition hover:bg-sky-400 disabled:opacity-60"
              >
                <Play className="h-3.5 w-3.5" />
                {running ? 'Streaming LangGraph Workflow…' : 'Run Multi-Agent Modernization Copilot'}
              </button>
              {error && <div className="rounded-lg border border-rose-500/40 bg-rose-500/10 p-2 text-[11px] text-rose-300">{error}</div>}
            </div>
          </div>

          {/* Live LangGraph Timeline */}
          <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-4">
            <h2 className="mb-2.5 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-slate-400">
              <Activity className="h-3.5 w-3.5 text-sky-400" /> LangGraph Execution Stream
            </h2>
            {liveEvents.length === 0 ? (
              <p className="text-xs text-slate-500">Click run to stream all 6 graph nodes, MCP calls, and guardrail checks live.</p>
            ) : (
              <ol className="space-y-2">
                {liveEvents.map((ev, i) => (
                  <li key={`${ev.node}-${i}`} className="rounded-lg border border-slate-800 bg-slate-950/70 p-2.5">
                    <div className="flex items-center justify-between">
                      <span className="text-xs font-medium text-slate-200">{ev.node}</span>
                      <span className="font-mono text-[10px] text-slate-400">{ev.latency_ms}ms</span>
                    </div>
                    <p className="mt-1 text-[11px] text-slate-400">{ev.summary}</p>
                  </li>
                ))}
              </ol>
            )}
          </div>
        </section>

        {/* Right Workspace */}
        <section className="space-y-4 lg:col-span-8">
          <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-800 bg-slate-900/60 p-2">
            <div className="flex flex-wrap gap-1">
              {(
                [
                  ['overview', 'Plan & Approval', ShieldCheck],
                  ['graph', 'Knowledge Graph', Network],
                  ['diff', 'PR Review', GitPullRequest],
                  ['mcp', 'MCP Server Tools', Wrench],
                  ['traces', 'Trace Waterfall', Terminal],
                ] as const
              ).map(([id, label, Icon]) => (
                <button
                  key={id}
                  onClick={() => setTab(id)}
                  className={`flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition ${
                    tab === id ? 'bg-sky-500/20 text-sky-300 border border-sky-500/40' : 'text-slate-400 hover:bg-slate-800'
                  }`}
                >
                  <Icon className="h-3.5 w-3.5" /> {label}
                </button>
              ))}
            </div>
            {result && !result.blocked && (
              <button
                onClick={downloadPlan}
                className="flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-xs text-slate-200 hover:border-sky-500/50"
              >
                <Download className="h-3.5 w-3.5" /> Export Plan (.md)
              </button>
            )}
          </div>

          {tab === 'overview' && (
            <div className="space-y-4">
              {result?.blocked && (
                <div className="rounded-xl border border-rose-500/40 bg-rose-500/10 p-4">
                  <div className="flex items-center gap-2 text-sm font-semibold text-rose-300">
                    <XCircle className="h-4 w-4" /> Blocked by Pre-LLM Guardrail
                  </div>
                  <p className="mt-1 text-xs text-rose-200">{result.block_reason}</p>
                </div>
              )}

              {result && !result.blocked && (
                <>
                  <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                    <MetricCard label="Citation Grounding" value={`${Math.round((result.eval_metrics?.citation_grounding || 0) * 100)}%`} accent="emerald" />
                    <MetricCard label="Blast Radius" value={`${result.impact_analysis?.impacted_ids.length || 0} svcs`} accent="sky" />
                    <MetricCard label="PR Findings (Hi/Crit)" value={`${result.eval_metrics?.high_critical_findings ?? 0}`} accent="amber" />
                    <MetricCard label="PII Redacted" value={`${result.eval_metrics?.pii_redacted_count ?? 0}`} accent="slate" />
                  </div>

                  <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-4">
                    <div className="mb-2 flex items-center justify-between">
                      <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400">Generated Modernization Plan</h3>
                      <span className="font-mono text-[10px] text-slate-400">
                        {result.provider_used} · {result.model_used} · ${result.estimated_cost_usd?.toFixed(4)}
                      </span>
                    </div>
                    <pre className="whitespace-pre-wrap rounded-lg border border-slate-800 bg-slate-950 p-3.5 font-sans text-xs leading-relaxed text-slate-200">
                      {result.modernization_plan}
                    </pre>
                  </div>

                  <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-4">
                    <h3 className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-400">Hybrid RAG Citations (BM25 + Vector RRF)</h3>
                    <div className="grid gap-2 sm:grid-cols-3">
                      {result.retrieved_docs?.map((d) => (
                        <div key={d.id} className="rounded-lg border border-slate-800 bg-slate-950 p-2.5">
                          <div className="font-mono text-[11px] text-sky-400">{d.id}</div>
                          <div className="mt-0.5 text-xs font-medium text-slate-200">{d.title}</div>
                          <div className="mt-1 font-mono text-[10px] text-slate-500">RRF {d.rrf_score} · BM25 {d.bm25_score} · Vec {d.vector_score}</div>
                        </div>
                      ))}
                    </div>
                  </div>

                  {/* Human-in-the-Loop Approval Gate */}
                  <div className="rounded-xl border border-amber-500/30 bg-amber-500/5 p-4">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div>
                        <h3 className="text-xs font-semibold uppercase tracking-wider text-amber-300">Human-in-the-Loop Architect Gate</h3>
                        <p className="text-[11px] text-slate-400">Current status: <span className="font-mono text-white">{result.approval_status}</span></p>
                      </div>
                      {result.approval_status === 'approved' && (
                        <span className="flex items-center gap-1 rounded-full bg-emerald-500/15 px-2.5 py-1 text-xs text-emerald-300">
                          <CheckCircle2 className="h-3.5 w-3.5" /> Signed off for delivery
                        </span>
                      )}
                    </div>
                    <div className="mt-3 flex flex-col gap-2 sm:flex-row">
                      <input
                        value={approvalNote}
                        onChange={(e) => setApprovalNote(e.target.value)}
                        placeholder="Optional architect review note / risk sign-off…"
                        className="flex-1 rounded-lg border border-slate-800 bg-slate-950 px-3 py-1.5 text-xs text-slate-200"
                      />
                      <button onClick={() => submitDecision('approved')} className="rounded-lg bg-emerald-500 px-3 py-1.5 text-xs font-semibold text-slate-950 hover:bg-emerald-400">Approve</button>
                      <button onClick={() => submitDecision('changes_requested')} className="rounded-lg border border-amber-500/40 bg-amber-500/15 px-3 py-1.5 text-xs font-medium text-amber-200 hover:bg-amber-500/25">Request Changes</button>
                      <button onClick={() => submitDecision('rejected')} className="rounded-lg border border-rose-500/40 bg-rose-500/15 px-3 py-1.5 text-xs font-medium text-rose-200 hover:bg-rose-500/25">Reject</button>
                    </div>
                  </div>
                </>
              )}

              {!result && (
                <div className="rounded-xl border border-dashed border-slate-800 bg-slate-900/40 p-8 text-center">
                  <p className="text-sm font-medium text-slate-300">Ready to run LangGraph Modernization Copilot</p>
                  <p className="mt-1 text-xs text-slate-500">Pick an enterprise scenario on the left and run it to compute dependency blast radius, cite architecture docs, review the PR diff, and gate sign-off.</p>
                </div>
              )}
            </div>
          )}

          {tab === 'graph' && (
            <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-4">
              <h3 className="mb-3 text-xs font-semibold uppercase tracking-wider text-slate-400">NetworkX Service Knowledge Graph</h3>
              <ServiceGraph nodes={graphNodes} edges={graphEdges} rootService={activeScenario?.root_service} />
            </div>
          )}

          {tab === 'diff' && (
            <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-4">
              <h3 className="mb-3 text-xs font-semibold uppercase tracking-wider text-slate-400">Automated PR Policy & Requirement Review</h3>
              {!result ? (
                <p className="text-xs text-slate-500">Run the workflow to inspect security, validation, logging, and accessibility findings.</p>
              ) : (
                <div className="space-y-2.5">
                  {result.code_review_findings?.map((f, i) => (
                    <div key={i} className={`rounded-lg border p-3 ${SEVERITY_STYLE[f.severity] || SEVERITY_STYLE.info}`}>
                      <div className="flex items-center gap-2 text-xs font-semibold">
                        <AlertTriangle className="h-3.5 w-3.5" /> [{f.severity.toUpperCase()}] {f.title}
                      </div>
                      <p className="mt-1 text-xs opacity-90">{f.recommendation}</p>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}

          {tab === 'mcp' && (
            <div className="space-y-4 rounded-xl border border-slate-800 bg-slate-900/60 p-4">
              <div>
                <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400">FastMCP Tool Registry (stdio + HTTP)</h3>
                <p className="mt-0.5 text-[11px] text-slate-500">Run <code className="text-sky-400">python -m app.mcp_server</code> to attach directly to Cursor, Claude Desktop, or VS Code MCP clients.</p>
              </div>
              <div className="grid gap-2 sm:grid-cols-2">
                {mcpTools.map((t) => (
                  <button
                    key={t.name}
                    onClick={() => {
                      setSelectedTool(t.name)
                      if (t.name === 'get_service_dependencies') setToolArgs('{"service_id":"payment-svc","max_hops":2}')
                      else if (t.name === 'search_requirements') setToolArgs('{"query":"Java 21 OAuth2 Kafka","top_k":3}')
                      else if (t.name === 'get_pr_diff') setToolArgs('{"scenario_id":"java21-payments"}')
                      else setToolArgs('{}')
                    }}
                    className={`rounded-lg border p-2.5 text-left ${selectedTool === t.name ? 'border-sky-500/60 bg-sky-500/10' : 'border-slate-800 bg-slate-950'}`}
                  >
                    <div className="font-mono text-xs text-sky-400">{t.name}</div>
                    <div className="mt-0.5 text-[11px] text-slate-400">{t.description}</div>
                  </button>
                ))}
              </div>
              <div className="flex flex-col gap-2 sm:flex-row">
                <input
                  value={toolArgs}
                  onChange={(e) => setToolArgs(e.target.value)}
                  className="flex-1 rounded-lg border border-slate-800 bg-slate-950 px-3 py-2 font-mono text-xs text-slate-200"
                />
                <button onClick={invokeMcp} className="rounded-lg bg-sky-500 px-4 py-2 text-xs font-semibold text-slate-950 hover:bg-sky-400">
                  Call Tool
                </button>
              </div>
              {toolOutput && (
                <pre className="max-h-72 overflow-auto rounded-lg border border-slate-800 bg-slate-950 p-3 font-mono text-[11px] text-emerald-300">
                  {toolOutput}
                </pre>
              )}
            </div>
          )}

          {tab === 'traces' && (
            <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-4">
              <h3 className="mb-3 text-xs font-semibold uppercase tracking-wider text-slate-400">Trace Waterfall (Local SQLite + Langfuse Cloud Sync)</h3>
              {spans.length === 0 ? (
                <p className="text-xs text-slate-500">No spans recorded yet. Run the workflow to inspect per-node latencies and metadata.</p>
              ) : (
                <div className="space-y-2">
                  {spans.map((s) => (
                    <div key={s.span_id} className="rounded-lg border border-slate-800 bg-slate-950 p-2.5">
                      <div className="flex items-center justify-between text-xs">
                        <span className="font-mono text-sky-300">{s.name}</span>
                        <span className="font-mono text-[11px] text-slate-400">{s.status} · {s.latency_ms}ms</span>
                      </div>
                      <pre className="mt-1 overflow-x-auto font-mono text-[10px] text-slate-500">{JSON.stringify(s.metadata)}</pre>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
        </section>
      </main>
    </div>
  )
}

function MetricCard({ label, value, accent }: { label: string; value: string; accent: string }) {
  const colors: Record<string, string> = {
    emerald: 'text-emerald-300',
    sky: 'text-sky-300',
    amber: 'text-amber-300',
    slate: 'text-slate-200',
  }
  return (
    <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-3">
      <div className="text-[11px] text-slate-400">{label}</div>
      <div className={`mt-1 font-mono text-lg font-semibold ${colors[accent]}`}>{value}</div>
    </div>
  )
}
