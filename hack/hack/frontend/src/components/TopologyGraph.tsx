import { useMemo } from 'react'
import ReactFlow, {
  Background,
  Controls,
  type Edge,
  type Node,
  MarkerType,
} from 'reactflow'
import 'reactflow/dist/style.css'
import type { Topology } from '../types'

const TIER_X: Record<string, number> = { edge: 0, app: 240, data: 500, infra: 240 }

export function TopologyGraph({
  topology,
  highlight,
}: {
  topology?: Topology
  highlight: Set<string>
}) {
  const { nodes, edges } = useMemo(() => {
    if (!topology) return { nodes: [] as Node[], edges: [] as Edge[] }
    const tierCounts: Record<string, number> = {}
    const nodes: Node[] = topology.services.map((s) => {
      const idx = tierCounts[s.tier] ?? 0
      tierCounts[s.tier] = idx + 1
      const y = s.tier === 'infra' ? 320 : idx * 90
      const active = highlight.has(s.id)
      return {
        id: s.id,
        position: { x: TIER_X[s.tier] ?? 250, y },
        data: { label: s.label },
        style: {
          background: active ? '#e4f2ec' : '#fffdf8',
          color: active ? '#0f6e56' : '#1c1914',
          border: `1px solid ${active ? '#9ecfbc' : '#ddd6c8'}`,
          borderRadius: 8,
          fontSize: 12,
          fontWeight: active ? 650 : 500,
          width: 150,
          padding: 6,
        },
      }
    })
    const edges: Edge[] = topology.dependencies.map((d, i) => ({
      id: `e-${i}`,
      source: d.source,
      target: d.target,
      animated: highlight.has(d.source) && highlight.has(d.target),
      style: { stroke: '#c9c0ae' },
      markerEnd: { type: MarkerType.ArrowClosed, color: '#c9c0ae' },
    }))
    return { nodes, edges }
  }, [topology, highlight])

  return (
    <div className="topology">
      <ReactFlow
        nodes={nodes}
        edges={edges}
        fitView
        nodesDraggable={false}
        nodesConnectable={false}
        elementsSelectable={false}
        proOptions={{ hideAttribution: true }}
      >
        <Background color="#e6e0d4" gap={18} />
        <Controls showInteractive={false} />
      </ReactFlow>
    </div>
  )
}
