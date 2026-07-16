import { useCallback, useReducer, useRef } from 'react'
import type {
  CourtState,
  Evidence,
  TrialState,
} from './types'

const EVENT_NAMES = [
  'run_started',
  'phase',
  'evidence_admitted',
  'investigator_result',
  'hypotheses',
  'trial_start',
  'prosecutor_case',
  'defence_case',
  'confidence_update',
  'subpoena_request',
  'subpoena_granted',
  'counterfactual_score',
  'verdict',
  'trial_end',
  'comparison',
  'remediation',
  'done',
  'error',
] as const

const initialState: CourtState = {
  status: 'idle',
  totalEvidence: 0,
  evidence: [],
  anomalies: [],
  dataGaps: [],
  hypotheses: [],
  trials: {},
  order: [],
  comparison: [],
}

type Action = { type: string; data: any }

function mergeEvidence(existing: Evidence[], incoming: Evidence[]): Evidence[] {
  const map = new Map(existing.map((e) => [e.id, e]))
  for (const e of incoming) map.set(e.id, e)
  return Array.from(map.values()).sort((a, b) =>
    a.timestamp.localeCompare(b.timestamp),
  )
}

function withTrial(
  state: CourtState,
  hid: string,
  update: (t: TrialState) => TrialState,
): CourtState {
  const current = state.trials[hid]
  if (!current) return state
  return { ...state, trials: { ...state.trials, [hid]: update(current) } }
}

function reducer(state: CourtState, action: Action): CourtState {
  const { data } = action
  switch (action.type) {
    case 'reset':
      return { ...initialState, status: 'running' }
    case 'run_started':
      return {
        ...state,
        status: 'running',
        model: data.model,
        incident: data.incident,
        topology: data.topology,
        incidentWindow: data.incident_window,
        totalEvidence: data.total_evidence,
      }
    case 'phase':
      return { ...state, phaseLabel: data.label }
    case 'evidence_admitted':
      return { ...state, evidence: mergeEvidence(state.evidence, data.evidence) }
    case 'investigator_result':
      return {
        ...state,
        investigatorSummary: data.incident_summary,
        anomalies: data.anomalies,
        dataGaps: data.data_gaps,
      }
    case 'hypotheses': {
      const trials: Record<string, TrialState> = {}
      const order: string[] = []
      for (const h of data.hypotheses) {
        order.push(h.id)
        trials[h.id] = {
          hypothesis: h,
          validations: [],
          confidence: [],
          subpoenas: [],
          meritObjectionIds: [],
          round: 0,
          status: 'pending',
        }
      }
      return { ...state, hypotheses: data.hypotheses, trials, order }
    }
    case 'trial_start':
      return withTrial(
        { ...state, activeHypothesis: data.hypothesis.id },
        data.hypothesis.id,
        (t) => ({ ...t, status: 'active' }),
      )
    case 'prosecutor_case':
      return withTrial(state, data.hypothesis_id, (t) => ({
        ...t,
        prosecutorCase: data.case,
        validations: data.validations,
        round: data.round,
      }))
    case 'defence_case':
      return withTrial(state, data.hypothesis_id, (t) => ({
        ...t,
        defence: data.defence,
      }))
    case 'confidence_update':
      return withTrial(state, data.hypothesis_id, (t) => ({
        ...t,
        confidence: [
          ...t.confidence,
          {
            round: data.round,
            prosecution: data.prosecution,
            defence: data.defence,
          },
        ],
      }))
    case 'subpoena_request':
      return withTrial(state, data.hypothesis_id, (t) => ({
        ...t,
        subpoenas: [
          ...t.subpoenas,
          { id: data.id, query: data.query, reason: data.reason },
        ],
      }))
    case 'subpoena_granted':
      return withTrial(state, data.hypothesis_id, (t) => ({
        ...t,
        subpoenas: t.subpoenas.map((s) =>
          s.id === data.id ? { ...s, evidence: data.evidence } : s,
        ),
      }))
    case 'counterfactual_score':
      return withTrial(state, data.hypothesis_id, (t) => ({
        ...t,
        score: data,
      }))
    case 'verdict':
      return withTrial(state, data.verdict.hypothesis_id, (t) => ({
        ...t,
        verdict: data.verdict,
        score: data.counterfactual_score,
        completeness: data.evidence_completeness,
        meritObjectionIds: data.meritorious_objection_ids ?? [],
      }))
    case 'trial_end':
      return withTrial(state, data.hypothesis_id, (t) => ({
        ...t,
        status: 'done',
      }))
    case 'comparison':
      return { ...state, comparison: data.rows }
    case 'remediation':
      return { ...state, remediation: data }
    case 'done':
      return { ...state, status: 'done', phaseLabel: 'Analysis complete' }
    case 'error':
      return { ...state, status: 'error', error: data.message }
    case 'stream_error':
      if (state.status === 'done' || state.status === 'error') return state
      return {
        ...state,
        status: 'error',
        error:
          'Lost connection to the investigation stream. Restart the backend and try again.',
      }
    default:
      return state
  }
}

export function useCourtroom() {
  const [state, dispatch] = useReducer(reducer, initialState)
  const sourceRef = useRef<EventSource | null>(null)

  const start = useCallback(() => {
    sourceRef.current?.close()
    dispatch({ type: 'reset', data: {} })
    const es = new EventSource('/api/run')
    sourceRef.current = es
    for (const name of EVENT_NAMES) {
      es.addEventListener(name, (ev) => {
        const msg = ev as MessageEvent
        let data: any = {}
        try {
          data = JSON.parse(msg.data)
        } catch {
          data = {}
        }
        dispatch({ type: name, data })
        if (name === 'done' || name === 'error') es.close()
      })
    }
    es.onerror = () => {
      if (es.readyState === EventSource.CLOSED) return
      dispatch({ type: 'stream_error', data: {} })
      es.close()
    }
  }, [])

  return { state, start }
}
