import { useEffect, useState } from 'react'
import './styles.css'
import { Dashboard } from './components/Dashboard'
import { useCourtroom } from './useCourtroom'
import type { IncidentMeta, Topology } from './types'

interface CasePreview {
  incident: IncidentMeta
  topology: Topology
  initial_evidence_count: number
  total_evidence_count: number
}

type NavId =
  | 'investigation'
  | 'timeline'
  | 'evidence'
  | 'hypotheses'
  | 'requests'
  | 'reports'

export default function App() {
  const { state, start } = useCourtroom()
  const [preview, setPreview] = useState<CasePreview | null>(null)
  const [manual, setManual] = useState<string | null>(null)
  const [advanced, setAdvanced] = useState(false)
  const [nav, setNav] = useState<NavId>('investigation')

  useEffect(() => {
    fetch('/api/case')
      .then((r) => r.json())
      .then(setPreview)
      .catch(() => setPreview(null))
  }, [])

  const selected = manual ?? state.activeHypothesis ?? state.order[0]

  if (state.status === 'idle') {
    return (
      <OpenCase
        preview={preview}
        onRun={() => {
          setManual(null)
          setNav('investigation')
          start()
        }}
      />
    )
  }

  return (
    <Dashboard
      state={state}
      selectedId={selected}
      onSelect={setManual}
      advanced={advanced}
      onAdvanced={setAdvanced}
      nav={nav}
      onNav={setNav}
    />
  )
}

function OpenCase({
  preview,
  onRun,
}: {
  preview: CasePreview | null
  onRun: () => void
}) {
  return (
    <div className="open-case">
      <div className="open-card">
        <div className="open-logo">⚖</div>
        <h1>Incident Courtroom</h1>
        <p className="tagline">
          AI-powered root cause investigation — evidence, causality, uncertainty,
          and next actions. Adversarial agents stay under the hood.
        </p>

        {preview && (
          <div className="case-preview">
            <div className="case-head">
              <span className="sev">{preview.incident.severity}</span>
              <code className="inc-id">{preview.incident.id}</code>
            </div>
            <h2>{preview.incident.title}</h2>
            <p>{preview.incident.summary}</p>
            <div className="cats">
              {preview.incident.evidence_categories.map((c) => (
                <span key={c.key} className="cat">
                  {c.available ? '✓' : '·'} {c.label}
                </span>
              ))}
            </div>
            <div className="ev-summary">
              {preview.initial_evidence_count} facts ready ·{' '}
              {preview.total_evidence_count - preview.initial_evidence_count}{' '}
              held for additional retrieval
            </div>
          </div>
        )}

        <button className="run-btn" onClick={onRun}>
          Start investigation
        </button>
        <p className="hint">
          First AI pass can take 30–60 seconds. Full analysis may take several
          minutes as each hypothesis is evaluated.
        </p>
      </div>
    </div>
  )
}
