import { useState } from 'react'
import type { ComparisonRow, Remediation } from '../types'
import { VerdictPill } from './ui'

export function FinalReport({
  comparison,
  remediation,
}: {
  comparison: ComparisonRow[]
  remediation?: Remediation
}) {
  const [approved, setApproved] = useState(false)

  return (
    <div className="final-report">
      <div className="result-banner">
        <h2>Investigation Result</h2>
        <p>Compared candidate hypotheses against admitted evidence</p>
      </div>

      <table className="compare">
        <thead>
          <tr>
            <th>Hypothesis</th>
            <th>Status</th>
            <th>Confidence</th>
            <th>Support</th>
            <th>Against</th>
            <th>Evidence score</th>
          </tr>
        </thead>
        <tbody>
          {comparison.map((r) => (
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
              <td>
                <div className="mini-bar">
                  <div
                    className="mini-fill"
                    style={{
                      width: `${Math.round(r.counterfactual_impact * 100)}%`,
                    }}
                  />
                </div>
                {(r.counterfactual_impact * 100).toFixed(0)}%
              </td>
            </tr>
          ))}
        </tbody>
      </table>

      {remediation && (
        <div className="remediation">
          <h3>Likely cause</h3>
          <div className="primary-cause">{remediation.primary_cause}</div>

          <div className="rem-grid">
            <div className="rem-block">
              <h4>Causal chain</h4>
              <div className="chain">
                {remediation.causal_chain.map((c, i) => (
                  <span key={i} className="chain-step">
                    {c}
                    {i < remediation.causal_chain.length - 1 && (
                      <span className="causal-arrow">→</span>
                    )}
                  </span>
                ))}
              </div>
            </div>

            <div className="rem-block">
              <h4>Contributing factors</h4>
              <ul>
                {remediation.contributing_factors.map((c, i) => (
                  <li key={i}>{c}</li>
                ))}
              </ul>
            </div>

            <div className="rem-block">
              <h4>Ruled out</h4>
              <ul>
                {remediation.not_supported.map((c, i) => (
                  <li key={i}>{c}</li>
                ))}
              </ul>
            </div>

            <div className="rem-block rem-action">
              <h4>Immediate actions</h4>
              <ul>
                {remediation.immediate_remediation.map((c, i) => (
                  <li key={i}>{c}</li>
                ))}
              </ul>
            </div>

            <div className="rem-block">
              <h4>Preventive controls</h4>
              <ul>
                {remediation.preventive_controls.map((c, i) => (
                  <li key={i}>{c}</li>
                ))}
              </ul>
            </div>
          </div>

          <button
            className={approved ? 'approve approved' : 'approve'}
            onClick={() => setApproved(true)}
            disabled={approved}
          >
            {approved ? 'Approved by on-call' : 'Approve remediation'}
          </button>
        </div>
      )}
    </div>
  )
}
