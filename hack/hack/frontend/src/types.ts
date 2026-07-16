export interface Evidence {
  id: string
  type: string
  source: string
  timestamp: string
  signal: string
  value: string | number
  unit: string
  reliability: string
  raw_reference: string
  description: string
}

export interface ServiceNode {
  id: string
  label: string
  tier: string
}

export interface DependencyEdge {
  source: string
  target: string
}

export interface Topology {
  services: ServiceNode[]
  dependencies: DependencyEdge[]
}

export interface Anomaly {
  id: string
  description: string
  service: string
  timestamp: string
  evidence_ids: string[]
}

export interface HypothesisSeed {
  id: string
  title: string
  statement: string
  suspected_service: string
}

export interface ProsecutorClaim {
  id: string
  text: string
  evidence_ids: string[]
  relation: string
  causal_step: string
}

export interface ProsecutorCase {
  hypothesis_id: string
  summary: string
  claims: ProsecutorClaim[]
  causal_order: string[]
  expected_observations: string[]
  unexplained_facts: string[]
  confidence: number
}

export interface RequestedEvidence {
  metric: string
  reason: string
  from_time: string
  to_time: string
}

export interface Objection {
  id: string
  target_claim_id: string
  type: string
  argument: string
  evidence_ids: string[]
}

export interface DefenceOutput {
  hypothesis_id: string
  objections: Objection[]
  requested_evidence: RequestedEvidence[]
  confidence: number
}

export interface Verdict {
  hypothesis_id: string
  verdict: string
  confidence_band: string
  reasoning: string
  supporting_claim_ids: string[]
  sustained_objection_ids: string[]
  overruled_objection_ids: string[]
  unresolved_questions: string[]
  recommended_action: string
}

export interface ClaimValidation {
  claim_id: string
  badge: 'VERIFIED' | 'INFERRED' | 'DISPUTED' | 'MISSING' | 'REJECTED'
  notes: string[]
}

export interface CounterfactualScore {
  temporal_consistency: number
  topology_consistency: number
  anomaly_coverage: number
  evidence_strength: number
  contradiction_penalty: number
  score: number
}

export interface Remediation {
  primary_cause: string
  causal_chain: string[]
  contributing_factors: string[]
  not_supported: string[]
  immediate_remediation: string[]
  preventive_controls: string[]
}

export interface ConfidencePoint {
  round: number
  prosecution: number
  defence: number
}

export interface SubpoenaEntry {
  id: string
  query: string
  reason: string
  evidence?: Evidence
}

export interface ComparisonRow {
  hypothesis_id: string
  title: string
  verdict: string
  confidence_band: string
  support: number
  contradictions: number
  counterfactual_impact: number
}

export interface TrialState {
  hypothesis: HypothesisSeed
  prosecutorCase?: ProsecutorCase
  validations: ClaimValidation[]
  defence?: DefenceOutput
  confidence: ConfidencePoint[]
  subpoenas: SubpoenaEntry[]
  score?: CounterfactualScore
  verdict?: Verdict
  completeness?: number
  meritObjectionIds: string[]
  round: number
  status: 'pending' | 'active' | 'done'
}

export interface IncidentMeta {
  id: string
  title: string
  summary: string
  severity: string
  evidence_categories: { key: string; label: string; available: boolean }[]
}

export interface CourtState {
  status: 'idle' | 'running' | 'done' | 'error'
  model?: string
  incident?: IncidentMeta
  topology?: Topology
  incidentWindow?: { start: string; end: string }
  totalEvidence: number
  evidence: Evidence[]
  anomalies: Anomaly[]
  dataGaps: string[]
  investigatorSummary?: string
  hypotheses: HypothesisSeed[]
  trials: Record<string, TrialState>
  order: string[]
  activeHypothesis?: string
  comparison: ComparisonRow[]
  remediation?: Remediation
  phaseLabel?: string
  error?: string
}
