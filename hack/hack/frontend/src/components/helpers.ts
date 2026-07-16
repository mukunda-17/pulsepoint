/** Shared helpers for investigation dashboard views. */

import type { CourtState, Evidence, TrialState } from '../types'
import { verdictLabel } from './ui'

export function shortTime(ts: string): string {
  const t = ts.split('T')[1] ?? ts
  return t.replace('Z', '').slice(0, 5)
}

export function formatWindow(start?: string, end?: string): string {
  if (!start || !end) return '—'
  const s = new Date(start)
  const e = new Date(end)
  const opts: Intl.DateTimeFormatOptions = {
    month: 'short',
    day: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
  }
  return `${s.toLocaleString(undefined, opts)} – ${e.toLocaleTimeString(undefined, {
    hour: 'numeric',
    minute: '2-digit',
  })}`
}

export function windowDuration(start?: string, end?: string): string {
  if (!start || !end) return '—'
  const ms = new Date(end).getTime() - new Date(start).getTime()
  const mins = Math.floor(ms / 60000)
  const secs = Math.floor((ms % 60000) / 1000)
  return `${mins}m ${secs.toString().padStart(2, '0')}s`
}

export function typeLabel(type: string): string {
  if (type === 'config') return 'Config Change'
  if (type === 'metric') return 'Metric'
  if (type === 'log') return 'Log'
  if (type === 'alert') return 'Alert'
  return type
}

export function signalTitle(signal: string): string {
  return signal.replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase())
}

export function trialCounts(trial: TrialState) {
  const support =
    trial.validations.filter(
      (v) => v.badge === 'VERIFIED' || v.badge === 'INFERRED',
    ).length || trial.prosecutorCase?.claims.length || 0
  const against = trial.defence?.objections.length ?? 0
  const missing =
    (trial.defence?.requested_evidence.length ?? 0) +
    (trial.prosecutorCase?.unexplained_facts.length ?? 0)
  return { support, against, missing }
}

export function trialConfidence(trial: TrialState): number {
  if (trial.score) return Math.round(trial.score.score * 100)
  const last = trial.confidence[trial.confidence.length - 1]
  if (last) return Math.round(last.prosecution * 100)
  if (trial.status === 'active') return 0
  return 0
}

export function leadingTrial(state: CourtState): TrialState | undefined {
  const ranked = state.order
    .map((id) => state.trials[id])
    .filter(Boolean)
  const confirmed = ranked.find((t) => t.verdict?.verdict === 'CONFIRMED')
  if (confirmed) return confirmed
  const probable = ranked.find((t) => t.verdict?.verdict === 'PROBABLE')
  if (probable) return probable
  return ranked.find((t) => t.status === 'active') ?? ranked[0]
}

export function evidenceValueLine(e: Evidence): string {
  return `${e.source} · ${String(e.value)}${e.unit ? ` ${e.unit}` : ''}`
}

export { verdictLabel }
