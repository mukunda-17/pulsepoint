import { useState } from 'react'
import type { Evidence, TrialState } from '../types'
import { ConfidenceChart } from './ConfidenceChart'
import {
  EvidenceBadge,
  EvidenceRef,
  Section,
  VerdictPill,
  shortTime,
  verdictLabel,
} from './ui'

function CausalChain({ order }: { order: string[] }) {
  return (
    <div className="causal-chain-flow">
      {order.map((s, i) => (
        <div key={i} className="chain-node">
          <div className="chain-card">{s}</div>
          {i < order.length - 1 && <div className="chain-arrow">↓</div>}
        </div>
      ))}
    </div>
  )
}

function claimEvidence(
  trial: TrialState,
  evidence: Evidence[],
): { id: string; e?: Evidence; badge?: string }[] {
  const case_ = trial.prosecutorCase
  if (!case_) return []
  const seen = new Set<string>()
  const rows: { id: string; e?: Evidence; badge?: string }[] = []
  for (const c of case_.claims) {
    const validation = trial.validations.find((v) => v.claim_id === c.id)
    for (const eid of c.evidence_ids) {
      if (seen.has(eid)) continue
      seen.add(eid)
      rows.push({
        id: eid,
        e: evidence.find((x) => x.id === eid),
        badge: validation?.badge,
      })
    }
  }
  return rows
}

export function HypothesisPanel({
  trial,
  evidence,
}: {
  trial: TrialState
  evidence: Evidence[]
}) {
  const [advanced, setAdvanced] = useState(false)
  const { prosecutorCase, validations, defence, subpoenas, score, verdict } =
    trial

  const supporting = claimEvidence(trial, evidence)
  const supportCount = supporting.filter(
    (r) => r.badge === 'VERIFIED' || r.badge === 'INFERRED' || !r.badge,
  ).length
  const contradictCount = defence?.objections.length ?? 0
  const missingCount =
    (defence?.requested_evidence.length ?? 0) +
    (prosecutorCase?.unexplained_facts.length ?? 0)

  const badgeFor = (claimId: string) =>
    validations.find((v) => v.claim_id === claimId)

  return (
    <div className="hyp-panel">
      <div className="hyp-hero">
        <div className="hyp-hero-main">
          <div className="hyp-kicker">
            <span className="hyp-id">{trial.hypothesis.id}</span>
            <span className="hyp-service">{trial.hypothesis.suspected_service}</span>
          </div>
          <h2>{trial.hypothesis.title}</h2>
          <p className="hyp-statement">{trial.hypothesis.statement}</p>
        </div>
        <div className="hyp-hero-side">
          {verdict ? (
            <>
              <VerdictPill verdict={verdict.verdict} />
              <div className="conf-band">
                Confidence <b>{verdict.confidence_band}</b>
              </div>
            </>
          ) : (
            <span className="analyzing">
              {trial.round === 2 ? 'Revising with new evidence…' : 'Analyzing…'}
            </span>
          )}
          <div className="stat-row">
            <div className="stat">
              <span className="stat-n mark-ok">✓ {supportCount}</span>
              <span className="stat-l">supporting</span>
            </div>
            <div className="stat">
              <span className="stat-n mark-bad">✗ {contradictCount}</span>
              <span className="stat-l">against</span>
            </div>
            <div className="stat">
              <span className="stat-n mark-miss">? {missingCount}</span>
              <span className="stat-l">missing</span>
            </div>
          </div>
        </div>
      </div>

      {prosecutorCase && (
        <Section title="Causal chain" meta="failure propagation">
          <CausalChain order={prosecutorCase.causal_order} />
        </Section>
      )}

      <div className="reason-grid">
        <Section title="Why we think this" meta="supporting evidence">
          {!prosecutorCase && (
            <p className="empty-hint">Building supporting case…</p>
          )}
          {prosecutorCase && (
            <ul className="reason-list">
              {prosecutorCase.claims.map((c) => {
                const v = badgeFor(c.id)
                const ok =
                  !v || v.badge === 'VERIFIED' || v.badge === 'INFERRED'
                return (
                  <li key={c.id} className={ok ? 'reason-ok' : 'reason-bad'}>
                    <span className="mark">{ok ? '✓' : '✗'}</span>
                    <div>
                      <div className="reason-text">{c.text}</div>
                      <div className="reason-meta">
                        {v && <EvidenceBadge badge={v.badge} />}
                        <span className="relation">{c.relation}</span>
                        {c.evidence_ids.map((id) => (
                          <EvidenceRef key={id} id={id} />
                        ))}
                      </div>
                    </div>
                  </li>
                )
              })}
            </ul>
          )}
        </Section>

        <Section title="Evidence against" meta="challenges">
          {!defence && (
            <p className="empty-hint">Checking for contradictions…</p>
          )}
          {defence && defence.objections.length === 0 && (
            <p className="empty-hint">No material contradictions found.</p>
          )}
          {defence && (
            <ul className="reason-list">
              {defence.objections.map((o) => {
                const sustained = verdict?.sustained_objection_ids.includes(o.id)
                const overruled = verdict?.overruled_objection_ids.includes(o.id)
                return (
                  <li key={o.id} className="reason-bad">
                    <span className="mark">✗</span>
                    <div>
                      <div className="reason-text">{o.argument}</div>
                      <div className="reason-meta">
                        <span className="obj-type">{o.type.replace(/_/g, ' ')}</span>
                        {sustained && (
                          <span className="tag tag-warn">material</span>
                        )}
                        {overruled && (
                          <span className="tag tag-muted">addressed</span>
                        )}
                        {o.evidence_ids.map((id) => (
                          <EvidenceRef key={id} id={id} />
                        ))}
                      </div>
                    </div>
                  </li>
                )
              })}
            </ul>
          )}
        </Section>
      </div>

      <Section title="Still required" meta="missing evidence">
        {(!defence || defence.requested_evidence.length === 0) &&
          (!prosecutorCase || prosecutorCase.unexplained_facts.length === 0) && (
            <p className="empty-hint">No outstanding evidence requests.</p>
          )}
        <ul className="checklist">
          {defence?.requested_evidence.map((r, i) => (
            <li key={`req-${i}`}>
              <span className="mark mark-miss">□</span>
              <div>
                <b>{r.metric}</b>
                <span className="muted"> — {r.reason}</span>
              </div>
            </li>
          ))}
          {prosecutorCase?.unexplained_facts.map((f, i) => (
            <li key={`gap-${i}`}>
              <span className="mark mark-miss">?</span>
              <div>{f}</div>
            </li>
          ))}
        </ul>

        {subpoenas.length > 0 && (
          <div className="fetched-block">
            <h4>Additional evidence retrieved</h4>
            {subpoenas.map((s) => (
              <div key={s.id} className="fetched-row">
                <span className={s.evidence ? 'mark mark-ok' : 'mark mark-miss'}>
                  {s.evidence ? '✓' : '…'}
                </span>
                <div>
                  <div className="fetched-query">{s.query}</div>
                  {s.evidence && (
                    <div className="fetched-ev">
                      <EvidenceRef id={s.evidence.id} />{' '}
                      {s.evidence.signal} = <b>{String(s.evidence.value)}</b>{' '}
                      {s.evidence.unit}
                      <span className="tl-time">
                        {' '}
                        @ {shortTime(s.evidence.timestamp)}
                      </span>
                    </div>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </Section>

      {verdict && (
        <Section title="Reasoning summary" meta={verdictLabel(verdict.verdict)}>
          <p className="verdict-reason">{verdict.reasoning}</p>
          <div className="action-box">
            <div className="action-label">Recommended next step</div>
            <div className="action-text">{verdict.recommended_action}</div>
          </div>
          {score && (
            <div className="score-inline">
              Evidence strength {(score.score * 100).toFixed(0)}% · completeness{' '}
              {Math.round((trial.completeness ?? 0) * 100)}%
            </div>
          )}
        </Section>
      )}

      <div className="advanced-wrap">
        <button
          className={`advanced-toggle ${advanced ? 'on' : ''}`}
          onClick={() => setAdvanced((v) => !v)}
        >
          {advanced ? 'Hide adversarial analysis' : 'View adversarial analysis'}
        </button>

        {advanced && (
          <div className="advanced-panel">
            <p className="advanced-hint">
              Internal multi-agent debate used to produce the investigation above.
              Agents stay invisible in normal mode.
            </p>
            <div className="adv-grid">
              <div className="adv-col">
                <h4>Supporting case</h4>
                {prosecutorCase ? (
                  <>
                    <p className="case-summary">{prosecutorCase.summary}</p>
                    {trial.confidence.length > 0 && (
                      <ConfidenceChart points={trial.confidence} />
                    )}
                  </>
                ) : (
                  <p className="empty-hint">Pending…</p>
                )}
              </div>
              <div className="adv-col">
                <h4>Challenge case</h4>
                {defence ? (
                  <ul className="adv-list">
                    {defence.objections.map((o) => (
                      <li key={o.id}>
                        <code>{o.id}</code> vs {o.target_claim_id}: {o.argument}
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="empty-hint">Pending…</p>
                )}
              </div>
              <div className="adv-col">
                <h4>Scoring</h4>
                {score ? (
                  <div className="score-grid">
                    <span>temporal {score.temporal_consistency.toFixed(2)}</span>
                    <span>topology {score.topology_consistency.toFixed(2)}</span>
                    <span>coverage {score.anomaly_coverage.toFixed(2)}</span>
                    <span>strength {score.evidence_strength.toFixed(2)}</span>
                    <span>penalty −{score.contradiction_penalty.toFixed(2)}</span>
                    <span className="score-total">
                      score {score.score.toFixed(2)}
                    </span>
                  </div>
                ) : (
                  <p className="empty-hint">Pending…</p>
                )}
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  )
}
