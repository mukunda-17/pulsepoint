import { useState } from 'react'
import type { Anomaly, Evidence, Topology } from '../types'
import { TopologyGraph } from './TopologyGraph'
import { EvidenceRef, shortTime } from './ui'

export function EvidenceBoard({
  evidence,
  anomalies,
  dataGaps,
  topology,
  highlight,
  newEvidenceIds,
}: {
  evidence: Evidence[]
  anomalies: Anomaly[]
  dataGaps: string[]
  topology?: Topology
  highlight: Set<string>
  newEvidenceIds: Set<string>
}) {
  const [tab, setTab] = useState<'timeline' | 'inventory' | 'anomalies'>(
    'timeline',
  )

  return (
    <aside className="evidence-board">
      <div className="board-title">
        <div>
          <h2>Evidence Timeline</h2>
          <p className="board-sub">Chronological facts admitted so far</p>
        </div>
        <span className="count-pill">{evidence.length} facts</span>
      </div>

      <TopologyGraph topology={topology} highlight={highlight} />

      <div className="tabs">
        <button
          className={tab === 'timeline' ? 'active' : ''}
          onClick={() => setTab('timeline')}
        >
          Timeline
        </button>
        <button
          className={tab === 'inventory' ? 'active' : ''}
          onClick={() => setTab('inventory')}
        >
          Inventory
        </button>
        <button
          className={tab === 'anomalies' ? 'active' : ''}
          onClick={() => setTab('anomalies')}
        >
          Anomalies
        </button>
      </div>

      <div className="board-scroll">
        {tab === 'timeline' && (
          <ol className="timeline">
            {evidence.map((e) => (
              <li
                key={e.id}
                className={newEvidenceIds.has(e.id) ? 'tl-item new' : 'tl-item'}
              >
                <span className="tl-time">{shortTime(e.timestamp)}</span>
                <span className="tl-rail">
                  <span className="tl-dot" data-type={e.type} />
                </span>
                <div className="tl-body">
                  <div className="tl-head">
                    <span className="tl-signal">{e.signal.replace(/_/g, ' ')}</span>
                    <span className="mark mark-ok" title="Admitted">
                      ✓
                    </span>
                  </div>
                  <div className="tl-value">
                    <b>{String(e.value)}</b>
                    {e.unit ? ` ${e.unit}` : ''}
                  </div>
                  <div className="tl-meta">
                    <EvidenceRef id={e.id} />
                    <span className="tl-src">{e.source}</span>
                    {newEvidenceIds.has(e.id) && (
                      <span className="tl-new">new</span>
                    )}
                  </div>
                </div>
              </li>
            ))}
            {evidence.length === 0 && (
              <p className="empty-hint">Waiting for initial telemetry…</p>
            )}
          </ol>
        )}

        {tab === 'inventory' && (
          <div className="inventory">
            {evidence.map((e) => (
              <div
                key={e.id}
                className={newEvidenceIds.has(e.id) ? 'inv-item new' : 'inv-item'}
              >
                <div className="inv-head">
                  <EvidenceRef id={e.id} />
                  <span className={`rel rel-${e.reliability}`}>
                    {e.reliability}
                  </span>
                  <span className="inv-type">{e.type}</span>
                </div>
                <p className="inv-desc">{e.description}</p>
                <div className="inv-ref">{e.raw_reference}</div>
              </div>
            ))}
          </div>
        )}

        {tab === 'anomalies' && (
          <div className="anomalies">
            {anomalies.map((a) => (
              <div key={a.id} className="anomaly">
                <div className="anomaly-head">
                  <code>{a.id}</code>
                  <span className="tl-src">{a.service}</span>
                  <span className="tl-time">{shortTime(a.timestamp)}</span>
                </div>
                <p>{a.description}</p>
                <div className="ev-ids">
                  {a.evidence_ids.map((id) => (
                    <EvidenceRef key={id} id={id} />
                  ))}
                </div>
              </div>
            ))}
            {dataGaps.length > 0 && (
              <div className="data-gaps">
                <h4>Still required</h4>
                <ul className="checklist">
                  {dataGaps.map((g, i) => (
                    <li key={i}>
                      <span className="mark mark-miss">□</span> {g}
                    </li>
                  ))}
                </ul>
              </div>
            )}
            {anomalies.length === 0 && dataGaps.length === 0 && (
              <p className="empty-hint">Anomalies appear after investigation starts.</p>
            )}
          </div>
        )}
      </div>
    </aside>
  )
}
