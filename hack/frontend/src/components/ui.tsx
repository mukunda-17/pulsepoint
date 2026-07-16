import type { ReactNode } from 'react'

export function EvidenceBadge({ badge }: { badge: string }) {
  const label =
    badge === 'VERIFIED'
      ? 'Supported'
      : badge === 'REJECTED'
        ? 'Invalid'
        : badge === 'MISSING'
          ? 'Missing'
          : badge === 'DISPUTED'
            ? 'Disputed'
            : badge === 'INFERRED'
              ? 'Inferred'
              : badge
  return (
    <span className={`badge badge-${badge.toLowerCase()}`}>{label}</span>
  )
}

const VERDICT_LABEL: Record<string, string> = {
  CONFIRMED: 'Likely Root Cause',
  PROBABLE: 'Probable Cause',
  INCONCLUSIVE: 'Inconclusive',
  REJECTED: 'Ruled Out',
}

const VERDICT_CLASS: Record<string, string> = {
  CONFIRMED: 'verdict-confirmed',
  PROBABLE: 'verdict-probable',
  INCONCLUSIVE: 'verdict-inconclusive',
  REJECTED: 'verdict-rejected',
}

export function verdictLabel(verdict: string): string {
  return VERDICT_LABEL[verdict] ?? verdict
}

export function VerdictPill({ verdict }: { verdict: string }) {
  return (
    <span className={`verdict-pill ${VERDICT_CLASS[verdict] ?? ''}`}>
      {verdictLabel(verdict)}
    </span>
  )
}

export function EvidenceRef({ id }: { id: string }) {
  return <code className="evref">{id}</code>
}

export function Bar({
  label,
  value,
  color,
}: {
  label: string
  value: number
  color: string
}) {
  const pct = Math.round(value * 100)
  return (
    <div className="bar-row">
      <div className="bar-label">
        <span>{label}</span>
        <span className="bar-value">{pct}%</span>
      </div>
      <div className="bar-track">
        <div
          className="bar-fill"
          style={{ width: `${pct}%`, background: color }}
        />
      </div>
    </div>
  )
}

export function Section({
  title,
  meta,
  children,
}: {
  title: string
  meta?: string
  children: ReactNode
}) {
  return (
    <section className="section">
      <header className="section-head">
        <h3>{title}</h3>
        {meta && <span className="section-meta">{meta}</span>}
      </header>
      <div className="section-body">{children}</div>
    </section>
  )
}

export function shortTime(ts: string): string {
  const t = ts.split('T')[1] ?? ts
  return t.replace('Z', '').slice(0, 8)
}

export function statusLabel(status: string, phaseLabel?: string): string {
  if (status === 'running') return phaseLabel ?? 'Investigating'
  if (status === 'done') return 'Analysis Complete'
  if (status === 'error') return 'Failed'
  return 'Ready'
}
