import { useEffect, useRef, useState } from 'react'

interface TelemetryStatus {
  evidence_source: string
  skip_search: boolean
  splunk_host: string
  index: string
  log_path: string
  log_exists: boolean
  last_log_time: string | null
  recent_count: number
  hec_configured: boolean
  generator_fresh: boolean
  pull_mode: string
}

interface TailLine {
  raw: string
  timestamp?: string
  level?: string
  service?: string
  message?: string
}

function shortHost(host: string) {
  try {
    return host ? new URL(host).host : '—'
  } catch {
    return host || '—'
  }
}

function shortTime(iso: string | null | undefined) {
  if (!iso) return '—'
  const t = iso.includes('T') ? iso.slice(11, 19) : iso
  return t || iso
}

export function LiveTelemetry({ compact = false }: { compact?: boolean }) {
  const [status, setStatus] = useState<TelemetryStatus | null>(null)
  const [lines, setLines] = useState<TailLine[]>([])
  const [live, setLive] = useState(false)
  const lastRaw = useRef<string>('')
  const boxRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    let cancelled = false

    const tick = async () => {
      try {
        const [sRes, tRes] = await Promise.all([
          fetch('/api/telemetry/status'),
          fetch('/api/telemetry/tail?n=40'),
        ])
        if (!sRes.ok || !tRes.ok) return
        const s = (await sRes.json()) as TelemetryStatus
        const t = (await tRes.json()) as { lines: TailLine[] }
        if (cancelled) return
        setStatus(s)
        const next = t.lines ?? []
        const newest = next.length ? next[next.length - 1]?.raw ?? '' : ''
        if (newest && newest !== lastRaw.current) {
          setLive(true)
          lastRaw.current = newest
          window.setTimeout(() => {
            if (!cancelled) setLive(false)
          }, 1200)
        }
        setLines(next)
      } catch {
        /* ignore poll errors */
      }
    }

    tick()
    const id = window.setInterval(tick, 2000)
    return () => {
      cancelled = true
      window.clearInterval(id)
    }
  }, [])

  useEffect(() => {
    if (boxRef.current) {
      boxRef.current.scrollTop = boxRef.current.scrollHeight
    }
  }, [lines])

  const isLive = live || Boolean(status?.generator_fresh)
  const pullLabel =
    status?.pull_mode === 'hec_mirror'
      ? 'HEC mirror'
      : status?.pull_mode === 'splunk_search'
        ? 'Splunk search'
        : status?.pull_mode ?? '—'

  return (
    <section className={`live-panel ${compact ? 'compact' : ''}`}>
      <div className="live-panel-head">
        <div className="live-panel-title">
          <h2>Live telemetry</h2>
          <p>Dummy app → Splunk HEC → investigation feed</p>
        </div>
        <div className={`live-status ${isLive ? 'on' : 'off'}`}>
          <span className="live-status-dot" />
          {isLive ? 'Receiving' : 'Idle'}
        </div>
      </div>

      <div className="live-facts">
        <div className="live-fact">
          <span className="live-fact-label">Source</span>
          <span className="live-fact-value">
            {status?.evidence_source ?? '—'} · {pullLabel}
          </span>
        </div>
        <div className="live-fact">
          <span className="live-fact-label">Index</span>
          <span className="live-fact-value mono">{status?.index ?? '—'}</span>
        </div>
        <div className="live-fact">
          <span className="live-fact-label">Host</span>
          <span className="live-fact-value mono" title={status?.splunk_host}>
            {shortHost(status?.splunk_host ?? '')}
          </span>
        </div>
        <div className="live-fact">
          <span className="live-fact-label">Last event</span>
          <span className="live-fact-value mono">
            {shortTime(status?.last_log_time)}
          </span>
        </div>
        <div className="live-fact">
          <span className="live-fact-label">HEC</span>
          <span className="live-fact-value">
            {status?.hec_configured ? 'Configured' : 'Not set'}
          </span>
        </div>
      </div>

      {!compact && (
        <div className="live-console" ref={boxRef}>
          {lines.length === 0 ? (
            <div className="live-empty">
              Waiting for generator. Run{' '}
              <code>python -u log_generator.py</code> in{' '}
              <code>log_generator/</code>.
            </div>
          ) : (
            lines.map((ln, i) => {
              const level = (ln.level ?? 'INFO').toUpperCase()
              return (
                <div key={`${ln.raw}-${i}`} className="live-row">
                  <span className="live-row-time">
                    {ln.timestamp?.slice(11, 19) ?? '—'}
                  </span>
                  <span className={`live-lvl lvl-${level.toLowerCase()}`}>
                    {level}
                  </span>
                  <span className="live-row-svc">{ln.service ?? '—'}</span>
                  <span className="live-row-msg">
                    {ln.message ?? ln.raw}
                  </span>
                </div>
              )
            })
          )}
        </div>
      )}
    </section>
  )
}
