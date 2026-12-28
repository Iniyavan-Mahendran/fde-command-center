import type { GraphEdge, GraphNode } from '../types'

interface Props {
  nodes: GraphNode[]
  edges: GraphEdge[]
  rootService?: string
}

const TIER_COLUMNS: Record<string, number> = {
  edge: 90,
  integration: 230,
  core: 390,
  infra: 560,
  analytics: 700,
  data: 700,
}

export function ServiceGraph({ nodes, edges, rootService }: Props) {
  const groups: Record<string, GraphNode[]> = {}
  for (const n of nodes) {
    const col = n.tier === 'analytics' ? 'analytics' : n.tier
    groups[col] = groups[col] || []
    groups[col].push(n)
  }

  const pos: Record<string, { x: number; y: number }> = {}
  Object.entries(groups).forEach(([tier, list]) => {
    const x = TIER_COLUMNS[tier] ?? 400
    const offset = tier === 'data' ? 190 : 0
    const spacing = tier === 'data' ? 76 : Math.min(82, 300 / Math.max(1, list.length))
    const startY = offset + 56
    list.forEach((node, idx) => {
      pos[node.id] = { x, y: startY + idx * spacing }
    })
  })

  return (
    <div className="w-full overflow-x-auto rounded-lg border border-slate-800 bg-slate-950/90 p-2">
      <svg viewBox="0 0 800 370" className="w-full min-w-[680px] h-[340px]">
        <defs>
          <marker id="arrow" markerWidth="8" markerHeight="6" refX="7" refY="3" orient="auto">
            <polygon points="0 0, 8 3, 0 6" fill="#475569" />
          </marker>
          <marker id="arrow-hot" markerWidth="8" markerHeight="6" refX="7" refY="3" orient="auto">
            <polygon points="0 0, 8 3, 0 6" fill="#38bdf8" />
          </marker>
        </defs>

        {edges.map((e, i) => {
          const a = pos[e.source]
          const b = pos[e.target]
          if (!a || !b) return null
          const mx = (a.x + b.x) / 2
          const my = (a.y + b.y) / 2 - 8
          return (
            <g key={`${e.source}-${e.target}-${i}`}>
              <path
                d={`M ${a.x + 54} ${a.y} Q ${mx} ${my} ${b.x - 54} ${b.y}`}
                fill="none"
                stroke={e.impacted ? '#38bdf8' : '#334155'}
                strokeWidth={e.impacted ? 2.2 : 1.2}
                strokeDasharray={e.protocol.includes('Async') || e.protocol.includes('MQ') ? '5 3' : undefined}
                markerEnd={e.impacted ? 'url(#arrow-hot)' : 'url(#arrow)'}
              />
            </g>
          )
        })}

        {nodes.map((n) => {
          const p = pos[n.id]
          if (!p) return null
          const isRoot = n.id === rootService
          const border = isRoot ? '#f59e0b' : n.impacted ? '#38bdf8' : '#334155'
          const fill = isRoot ? '#271a06' : n.impacted ? '#082f49' : '#0f172a'
          return (
            <g key={n.id} transform={`translate(${p.x - 56}, ${p.y - 22})`}>
              <rect width="112" height="44" rx="7" fill={fill} stroke={border} strokeWidth={isRoot ? 2.2 : n.impacted ? 1.8 : 1} />
              <text x="56" y="18" textAnchor="middle" fill="#f1f5f9" fontSize="10" fontWeight="600">
                {n.label.slice(0, 17)}
              </text>
              <text x="56" y="33" textAnchor="middle" fill={isRoot ? '#fcd34d' : n.impacted ? '#7dd3fc' : '#94a3b8'} fontSize="8.5" fontFamily="monospace">
                {n.java !== 'N/A' ? `Java ${n.java}` : n.tier.toUpperCase()}
              </text>
            </g>
          )
        })}
      </svg>
      <div className="mt-1 flex flex-wrap gap-4 px-2 text-[11px] text-slate-400">
        <span className="flex items-center gap-1.5"><span className="h-2.5 w-2.5 rounded-sm border border-amber-400 bg-amber-950" /> Target Service</span>
        <span className="flex items-center gap-1.5"><span className="h-2.5 w-2.5 rounded-sm border border-sky-400 bg-sky-950" /> Blast Radius (≤2 hops)</span>
        <span className="flex items-center gap-1.5"><span className="h-0.5 w-5 border-t border-dashed border-slate-400" /> Async Event / MQ</span>
      </div>
    </div>
  )
}
