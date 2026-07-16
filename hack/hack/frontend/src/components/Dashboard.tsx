import { useMemo, useState } from 'react'
import type { CourtState, Evidence, TrialState } from '../types'
import {
  formatWindow,
  shortTime,
  signalTitle,
  trialConfidence,
  trialCounts,
  typeLabel,
  evidenceValueLine,
  verdictLabel,
} from './helpers'
import { VerdictPill } from './ui'
import { LiveTelemetry } from './LiveTelemetry'

type NavId =
  | 'investigation'
  | 'timeline'
  | 'evidence'
  | 'hypotheses'
  | 'requests'
  | 'reports'

const NAV: { id: NavId; label: string; icon: string }[] = [
  { id: 'investigation', label: 'Investigation', icon: '◈' },
  { id: 'timeline', label: 'Timeline', icon: '☰' },
  { id: 'evidence', label: 'Evidence', icon: '▦' },
  { id: 'hypotheses', label: 'Hypotheses', icon: '◎' },
  { id: 'requests', label: 'Requests', icon: '↗' },
  { id: 'reports', label: 'Reports', icon: '☰' },
]

type LevelFilter = 'ALL' | 'ERROR' | 'WARN' | 'INFO'

export function Dashboard({
  state,
  selectedId,
  onSelect,
  advanced,
  onAdvanced,
  nav,
  onNav,
}: {
  state: CourtState
  selectedId?: string
  onSelect: (id: string) => void
  advanced: boolean
  onAdvanced: (v: boolean) => void
  nav: NavId
  onNav: (id: NavId) => void
}) {
  const [levelFilter, setLevelFilter] = useState<LevelFilter>('ALL')

  const selected = selectedId ? state.trials[selectedId] : undefined
  const lead =
    selected ??
    state.order.map((id) => state.trials[id]).find((t) => t?.status === 'active') ??
    state.order.map((id) => state.trials[id])[0]

  const services = new Set(state.evidence.map((e) => e.source))
  const alerts = state.evidence.filter((e) => e.type === 'alert').length
  const leadCounts = lead ? trialCounts(lead) : { support: 0, against: 0, missing: 0 }

  const allRequests = state.order.flatMap((id) => {
    const t = state.trials[id]
    return (t?.subpoenas ?? []).map((s) => ({
      ...s,
      hypothesisId: id,
    }))
  })
  const pendingReqs = state.order.flatMap((id) => {
    const t = state.trials[id]
    if (!t?.defence) return []
    return t.defence.requested_evidence
      .filter(
        (r) =>
          !t.subpoenas.some((s) =>
            s.query.toLowerCase().includes(r.metric.toLowerCase().slice(0, 12)),
          ),
      )
      .map((r) => ({
        id: `pending-${id}-${r.metric}`,
        query: r.metric,
        reason: r.reason,
        hypothesisId: id,
        evidence: undefined as undefined,
      }))
  })
  const requests = [...allRequests, ...pendingReqs]

  const whyPoints =
    lead?.prosecutorCase?.claims.slice(0, 4).map((c) => c.text) ??
    state.anomalies.slice(0, 4).map((a) => a.description)

  const gaps =
    lead?.defence?.requested_evidence.map((r) => r.metric) ??
    state.dataGaps.slice(0, 4)

  const nextSteps = lead?.verdict
    ? [lead.verdict.recommended_action]
    : state.remediation?.immediate_remediation.slice(0, 3) ?? []

  const statusText =
    state.status === 'done'
      ? 'Complete'
      : state.status === 'error'
        ? 'Failed'
        : 'Investigating'

  const filteredEvidence = useMemo(
    () => filterByLevel(state.evidence, levelFilter),
    [state.evidence, levelFilter],
  )

  return (
    <div className="dash">
      <aside className="dash-nav">
        <div className="nav-brand">
          <div className="nav-logo" aria-hidden>
            ⚖
          </div>
          <div>
            <div className="nav-title">Incident Courtroom</div>
            <div className="nav-sub">AI root cause analysis</div>
          </div>
        </div>

        <nav className="nav-list">
          {NAV.map((item) => (
            <button
              key={item.id}
              className={`nav-item ${nav === item.id ? 'active' : ''}`}
              onClick={() => onNav(item.id)}
            >
              <span className="nav-icon">{item.icon}</span>
              {item.label}
            </button>
          ))}
        </nav>

        <div className="nav-footer">
          <div className="adv-label">
            <div>Advanced View</div>
            <div className="adv-sub">Show adversarial analysis</div>
          </div>
          <button
            className={`toggle ${advanced ? 'on' : ''}`}
            onClick={() => onAdvanced(!advanced)}
            aria-pressed={advanced}
            title="Toggle adversarial analysis"
          >
            <span className="toggle-knob" />
          </button>
        </div>
      </aside>

      <div className="dash-body">
        <header className="dash-top">
          <div className="dash-top-left">
            <div className="inc-title-row">
              <h1>Incident #{state.incident?.id ?? '—'}</h1>
              <span className={`status-badge status-${state.status}`}>
                {statusText}
              </span>
            </div>
            <p className="inc-desc">
              {state.investigatorSummary ??
                state.incident?.summary ??
                'Evidence-backed root cause investigation'}
            </p>
          </div>
          <div className="dash-top-right">
            <div className="data-sources">
              <span className="ds-label">Data Sources</span>
              <div className="ds-icons">
                {(state.incident?.evidence_categories ?? [])
                  .slice(0, 4)
                  .map((c) => (
                    <span key={c.key} className="ds-pill" title={c.label}>
                      {c.label.slice(0, 1)}
                    </span>
                  ))}
              </div>
            </div>
            <div className="window-chip">
              {formatWindow(
                state.incidentWindow?.start,
                state.incidentWindow?.end,
              )}
            </div>
          </div>
        </header>

        {state.error && (
          <div className="error-banner">Investigation failed: {state.error}</div>
        )}

        <div className="dash-main">
          <div className="dash-center">
            {nav === 'investigation' && (
              <>
                <LiveTelemetry compact={false} />
                <div className="stat-row">
                  <StatCard
                    label="Analysis Window"
                    value={windowDurationSafe(state)}
                    sub={formatWindow(
                      state.incidentWindow?.start,
                      state.incidentWindow?.end,
                    )}
                  />
                  <StatCard
                    label="Services Impacted"
                    value={String(services.size || '—')}
                    sub={[...services].slice(0, 3).join(', ') || 'Collecting…'}
                  />
                  <StatCard
                    label="Anomalies"
                    value={String(state.anomalies.length || 0)}
                    sub={`${alerts} alert-type facts`}
                  />
                  <StatCard
                    label="Evidence Items"
                    value={String(state.evidence.length)}
                    sub={`${leadCounts.support} supporting · ${leadCounts.against} against`}
                  />
                </div>

                <section className="card overview-card">
                  <div className="card-head">
                    <h2>Investigation overview</h2>
                    <span className="card-meta">
                      {state.phaseLabel ?? statusText}
                    </span>
                  </div>
                  <div className="overview-body">
                    <p className="overview-blurb">
                      {state.investigatorSummary ??
                        state.incident?.summary ??
                        'Waiting for investigator…'}
                    </p>
                    {lead && (
                      <div className="lead-box">
                        <div className="lead-label">Lead hypothesis</div>
                        <div className="lead-title">{lead.hypothesis.title}</div>
                        <p className="lead-copy">{lead.hypothesis.statement}</p>
                        {lead.verdict && (
                          <div className="lead-verdict">
                            <VerdictPill verdict={lead.verdict.verdict} />
                          </div>
                        )}
                      </div>
                    )}
                  </div>
                </section>

                <section className="card">
                  <div className="card-head">
                    <h2>Detected anomalies</h2>
                    <span className="card-meta">
                      {state.anomalies.length} flagged
                    </span>
                  </div>
                  {state.anomalies.length === 0 ? (
                    <p className="empty pad">
                      {state.status === 'running'
                        ? 'Investigator is scanning admitted evidence…'
                        : 'No anomalies yet.'}
                    </p>
                  ) : (
                    <ul className="anomaly-list">
                      {state.anomalies.map((a) => (
                        <li key={a.id} className="anomaly-item">
                          <div className="anomaly-top">
                            <code>{a.id}</code>
                            <span className="tag">{a.service}</span>
                            <span className="evt-time">
                              {shortTime(a.timestamp)}
                            </span>
                          </div>
                          <div>{a.description}</div>
                          <div className="evt-sub">
                            cites {a.evidence_ids.join(', ') || '—'}
                          </div>
                        </li>
                      ))}
                    </ul>
                  )}
                </section>
              </>
            )}

            {nav === 'timeline' && (
              <section className="card">
                <div className="card-head">
                  <h2>Timeline of Key Events</h2>
                  <span className="card-meta">
                    {filteredEvidence.length} shown · {state.evidence.length}{' '}
                    admitted
                  </span>
                </div>
                <div className="filter-chips">
                  {(['ALL', 'ERROR', 'WARN', 'INFO'] as LevelFilter[]).map(
                    (f) => (
                      <button
                        key={f}
                        type="button"
                        className={`chip ${levelFilter === f ? 'on' : ''}`}
                        onClick={() => setLevelFilter(f)}
                      >
                        {f}
                      </button>
                    ),
                  )}
                </div>
                <ol className="evt-timeline">
                  {filteredEvidence.length === 0 && (
                    <li className="empty">No events for this filter.</li>
                  )}
                  {filteredEvidence.map((e) => (
                    <li key={e.id} className="evt">
                      <div className="evt-time">{shortTime(e.timestamp)}</div>
                      <div className="evt-rail">
                        <span
                          className="evt-dot"
                          data-type={e.signal || e.type}
                        />
                      </div>
                      <div className="evt-body">
                        <div className="evt-top">
                          <div>
                            <div className="evt-title">
                              {e.source} · {signalTitle(e.signal)}
                            </div>
                            <div className="evt-sub">
                              {evidenceValueLine(e)}
                            </div>
                          </div>
                          <div className="evt-tags">
                            <span
                              className={`tag level-${String(e.signal).toLowerCase()}`}
                            >
                              {String(e.signal).toUpperCase()}
                            </span>
                            <span className={`tag type-${e.type}`}>
                              {typeLabel(e.type)}
                            </span>
                          </div>
                        </div>
                      </div>
                    </li>
                  ))}
                </ol>
              </section>
            )}

            {nav === 'hypotheses' && (
              <section className="card">
                <div className="card-head">
                  <h2>Competing hypotheses</h2>
                  <span className="card-meta">
                    {state.order.length || 0} candidates
                  </span>
                </div>
                <div className="hyp-cards">
                  {state.order.length === 0 && (
                    <div className="empty pad">
                      <div className="spinner sm" />
                      <p>
                        {state.phaseLabel ??
                          'Proposing candidate causes… First pass may take 30–60s.'}
                      </p>
                    </div>
                  )}
                  {state.order.map((id, idx) => {
                    const t = state.trials[id]
                    const counts = trialCounts(t)
                    const conf = trialConfidence(t)
                    const expanded =
                      (selectedId ?? lead?.hypothesis.id) === id
                    return (
                      <button
                        key={id}
                        className={`hyp-card ${expanded ? 'expanded' : ''} ${
                          t.status
                        }`}
                        onClick={() => onSelect(id)}
                      >
                        <div className="hyp-card-top">
                          <div className="hyp-card-title">
                            <span className="hyp-num">{idx + 1}.</span>
                            {t.hypothesis.title}
                          </div>
                          {t.verdict ? (
                            <VerdictPill verdict={t.verdict.verdict} />
                          ) : t.status === 'active' ? (
                            <span className="live-pill">Analyzing</span>
                          ) : null}
                        </div>
                        <p className="hyp-blurb">{t.hypothesis.statement}</p>
                        <div className="conf-row">
                          <span>Confidence</span>
                          <div className="conf-track">
                            <div
                              className="conf-fill"
                              style={{ width: `${conf}%` }}
                            />
                          </div>
                          <b>{conf || '—'}%</b>
                        </div>
                        <div className="count-boxes">
                          <div className="cbox support">
                            <b>{counts.support}</b>
                            <span>Supporting</span>
                          </div>
                          <div className="cbox against">
                            <b>{counts.against}</b>
                            <span>Against</span>
                          </div>
                          <div className="cbox missing">
                            <b>{counts.missing}</b>
                            <span>Missing</span>
                          </div>
                        </div>
                        <div className="evt-sub">
                          Suspected service: {t.hypothesis.suspected_service}
                        </div>
                      </button>
                    )
                  })}
                </div>
              </section>
            )}

            {nav === 'evidence' && (
              <section className="card">
                <div className="card-head">
                  <h2>Evidence Inventory</h2>
                  <span className="card-meta">
                    {state.evidence.length} items
                  </span>
                </div>
                <div className="inv-grid">
                  {state.evidence.length === 0 && (
                    <p className="empty pad">No evidence admitted yet.</p>
                  )}
                  {state.evidence.map((e) => (
                    <div key={e.id} className="inv-card">
                      <div className="inv-card-head">
                        <code>{e.id}</code>
                        <span className={`tag type-${e.type}`}>
                          {typeLabel(e.type)}
                        </span>
                      </div>
                      <div className="evt-title">
                        {e.source} · {signalTitle(e.signal)}
                      </div>
                      <p>{e.description}</p>
                      <div className="evt-sub">{evidenceValueLine(e)}</div>
                    </div>
                  ))}
                </div>
              </section>
            )}

            {nav === 'requests' && (
              <section className="card requests-card">
                <div className="card-head">
                  <h2>Additional Evidence Requested</h2>
                  <span className="card-meta">{requests.length} items</span>
                </div>
                {requests.length === 0 ? (
                  <p className="empty pad">
                    No additional evidence requested yet. Defence subpoenas
                    appear here during trials.
                  </p>
                ) : (
                  <div className="req-grid">
                    {requests.map((r) => (
                      <div key={r.id} className="req-card">
                        <div className="req-title">{r.query}</div>
                        <div className="req-why">
                          <span>Why</span> {r.reason}
                        </div>
                        <div
                          className={`req-status ${
                            r.evidence ? 'done' : 'pending'
                          }`}
                        >
                          {r.evidence ? 'Completed' : 'Pending'}
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </section>
            )}

            {nav === 'reports' && (
              <section className="card">
                <div className="card-head">
                  <h2>Investigation Report</h2>
                </div>
                {state.comparison.length === 0 ? (
                  <p className="empty pad">
                    Report appears after all hypothesis trials finish.
                  </p>
                ) : (
                  <>
                    {state.remediation && (
                      <div className="report-body">
                        <div className="primary-cause">
                          {state.remediation.primary_cause}
                        </div>
                        <div className="report-cols">
                          <div>
                            <h4>Causal chain</h4>
                            <p>
                              {state.remediation.causal_chain.join(' → ')}
                            </p>
                          </div>
                          <div>
                            <h4>Immediate actions</h4>
                            <ul>
                              {state.remediation.immediate_remediation.map(
                                (a, i) => (
                                  <li key={i}>{a}</li>
                                ),
                              )}
                            </ul>
                          </div>
                        </div>
                      </div>
                    )}
                    <table className="compare">
                      <thead>
                        <tr>
                          <th>Hypothesis</th>
                          <th>Status</th>
                          <th>Confidence</th>
                          <th>Support</th>
                          <th>Against</th>
                        </tr>
                      </thead>
                      <tbody>
                        {state.comparison.map((r) => (
                          <tr key={r.hypothesis_id}>
                            <td>
                              <code>{r.hypothesis_id}</code> {r.title}
                            </td>
                            <td>
                              <VerdictPill verdict={r.verdict} />
                            </td>
                            <td>{r.confidence_band}</td>
                            <td>{r.support}</td>
                            <td>{r.contradictions}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </>
                )}
              </section>
            )}

            {advanced && lead && <AdvancedPanel trial={lead} />}
          </div>

          <aside className="result-rail">
            <div className="result-card">
              <div className="result-head">
                <span className="result-check">✓</span>
                <div>
                  <div className="result-kicker">Investigation Result</div>
                  <h3>
                    {lead?.verdict
                      ? verdictLabel(lead.verdict.verdict)
                      : state.status === 'running'
                        ? 'In progress'
                        : 'Awaiting analysis'}
                  </h3>
                </div>
              </div>

              {lead && (
                <>
                  <div className="result-cause">{lead.hypothesis.title}</div>
                  <div className="result-conf">
                    Confidence{' '}
                    <b>
                      {lead.verdict?.confidence_band ?? '—'}
                      {trialConfidence(lead)
                        ? ` (${trialConfidence(lead)}%)`
                        : ''}
                    </b>
                  </div>
                  <p className="result-summary">
                    {lead.verdict?.reasoning ?? lead.hypothesis.statement}
                  </p>
                </>
              )}

              <div className="result-block">
                <h4>Why we think this</h4>
                <ul className="check-list">
                  {whyPoints.length === 0 && (
                    <li className="muted">Gathering supporting evidence…</li>
                  )}
                  {whyPoints.map((p, i) => (
                    <li key={i}>
                      <span className="mk ok">✓</span>
                      <span>{p}</span>
                    </li>
                  ))}
                </ul>
              </div>

              <div className="result-block">
                <h4>Evidence Gaps</h4>
                <ul className="check-list">
                  {gaps.length === 0 && (
                    <li className="muted">No outstanding gaps.</li>
                  )}
                  {gaps.map((g, i) => (
                    <li key={i}>
                      <span className="mk miss">?</span>
                      <span>{g}</span>
                    </li>
                  ))}
                </ul>
              </div>

              <div className="result-block">
                <h4>Recommended Next Steps</h4>
                <ul className="check-list">
                  {nextSteps.length === 0 && (
                    <li className="muted">Actions appear after verdict.</li>
                  )}
                  {nextSteps.map((s, i) => (
                    <li key={i}>
                      <span className="mk next">→</span>
                      <span>{s}</span>
                    </li>
                  ))}
                </ul>
              </div>

              <button
                className="btn-ghost"
                type="button"
                onClick={() => onNav('requests')}
              >
                View All Requests
              </button>
            </div>
          </aside>
        </div>

        <footer className="dash-foot">
          <span>
            All claims are evidence-bound. Tabs show distinct investigation
            views.
          </span>
          <span>
            {state.model ? `Model ${state.model} · ` : ''}
            {state.phaseLabel ?? statusText}
          </span>
        </footer>
      </div>
    </div>
  )
}

function filterByLevel(evidence: Evidence[], filter: LevelFilter): Evidence[] {
  if (filter === 'ALL') return evidence
  return evidence.filter(
    (e) => String(e.signal).toUpperCase() === filter,
  )
}

function windowDurationSafe(state: CourtState) {
  const start = state.incidentWindow?.start
  const end = state.incidentWindow?.end
  if (!start || !end) return '—'
  const ms = new Date(end).getTime() - new Date(start).getTime()
  const mins = Math.floor(ms / 60000)
  const secs = Math.floor((ms % 60000) / 1000)
  return `${mins}m ${secs.toString().padStart(2, '0')}s`
}

function StatCard({
  label,
  value,
  sub,
}: {
  label: string
  value: string
  sub: string
}) {
  return (
    <div className="stat-card">
      <div className="stat-label">{label}</div>
      <div className="stat-value">{value}</div>
      <div className="stat-sub">{sub}</div>
    </div>
  )
}

function AdvancedPanel({ trial }: { trial: TrialState }) {
  return (
    <section className="card advanced-card">
      <div className="card-head">
        <h2>Adversarial Analysis</h2>
        <span className="card-meta">Internal multi-agent debate</span>
      </div>
      <div className="adv-grid">
        <div>
          <h4>Supporting case</h4>
          <p>{trial.prosecutorCase?.summary ?? 'Pending…'}</p>
        </div>
        <div>
          <h4>Challenges</h4>
          <ul>
            {(trial.defence?.objections ?? []).map((o) => (
              <li key={o.id}>{o.argument}</li>
            ))}
            {!trial.defence && <li>Pending…</li>}
          </ul>
        </div>
        <div>
          <h4>Evidence score</h4>
          {trial.score ? (
            <ul className="mono">
              <li>temporal {trial.score.temporal_consistency.toFixed(2)}</li>
              <li>topology {trial.score.topology_consistency.toFixed(2)}</li>
              <li>coverage {trial.score.anomaly_coverage.toFixed(2)}</li>
              <li>strength {trial.score.evidence_strength.toFixed(2)}</li>
              <li>score {trial.score.score.toFixed(2)}</li>
            </ul>
          ) : (
            <p>Pending…</p>
          )}
        </div>
      </div>
    </section>
  )
}
