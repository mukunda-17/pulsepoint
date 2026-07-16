"""Pydantic contracts for the Incident Courtroom.

Two families of models:

1. Internal/domain models (Evidence, topology, etc.) used to represent the
   machine-verifiable telemetry store. These may use defaults freely.
2. Agent I/O models used as OpenAI structured-output schemas. Keep every field
   required (no `Field(default=...)`) so parsing stays strict.
"""

from __future__ import annotations

from typing import List, Union

from pydantic import BaseModel


# ---------------------------------------------------------------------------
# Domain models (telemetry store / ledger). Defaults allowed here.
# ---------------------------------------------------------------------------

EvidenceValue = Union[float, int, str]


class Evidence(BaseModel):
    """A single machine-verifiable telemetry fact."""

    id: str
    type: str  # metric | log | config | alert | topology
    source: str  # service name that emitted it
    timestamp: str  # ISO 8601
    signal: str  # e.g. connection_pool_utilization
    value: EvidenceValue
    unit: str
    reliability: str  # direct | inferred
    raw_reference: str  # pointer into raw telemetry, e.g. metrics.json:481
    description: str = ""
    # Sealed evidence is only admitted after a granted subpoena.
    sealed: bool = False
    unlock_keywords: List[str] = []


class ServiceNode(BaseModel):
    id: str
    label: str
    tier: str  # edge | app | data | infra


class DependencyEdge(BaseModel):
    # "source calls/depends on target"
    source: str
    target: str


class Topology(BaseModel):
    services: List[ServiceNode]
    dependencies: List[DependencyEdge]


class IncidentWindow(BaseModel):
    start: str
    end: str


# ---------------------------------------------------------------------------
# Agent I/O models (OpenAI structured output). NO defaults allowed.
# ---------------------------------------------------------------------------


class Anomaly(BaseModel):
    id: str
    description: str
    service: str
    timestamp: str
    evidence_ids: List[str]


class HypothesisSeed(BaseModel):
    id: str  # H-01, H-02, H-03
    title: str
    statement: str
    suspected_service: str


class InvestigatorOutput(BaseModel):
    incident_summary: str
    anomalies: List[Anomaly]
    data_gaps: List[str]
    hypotheses: List[HypothesisSeed]


class ProsecutorClaim(BaseModel):
    id: str
    text: str
    evidence_ids: List[str]
    relation: str  # precedes | causes | correlates | supports
    causal_step: str


class ProsecutorCase(BaseModel):
    hypothesis_id: str
    summary: str
    claims: List[ProsecutorClaim]
    causal_order: List[str]  # ordered service/event labels
    expected_observations: List[str]
    unexplained_facts: List[str]
    confidence: float


class RequestedEvidence(BaseModel):
    metric: str
    reason: str
    from_time: str
    to_time: str


class Objection(BaseModel):
    id: str
    target_claim_id: str
    type: str  # timeline_contradiction | alternative_explanation | missing_link | evidence_quality | counterfactual
    argument: str
    evidence_ids: List[str]


class DefenceOutput(BaseModel):
    hypothesis_id: str
    objections: List[Objection]
    requested_evidence: List[RequestedEvidence]
    # Confidence (0..1) that the hypothesis is NOT the true root cause.
    confidence: float


class Verdict(BaseModel):
    hypothesis_id: str
    verdict: str  # CONFIRMED | PROBABLE | INCONCLUSIVE | REJECTED
    confidence_band: str  # High | Medium | Low
    reasoning: str
    supporting_claim_ids: List[str]
    sustained_objection_ids: List[str]
    overruled_objection_ids: List[str]
    unresolved_questions: List[str]
    recommended_action: str


class RemediationReport(BaseModel):
    primary_cause: str
    causal_chain: List[str]
    contributing_factors: List[str]
    not_supported: List[str]
    immediate_remediation: List[str]
    preventive_controls: List[str]


# ---------------------------------------------------------------------------
# Derived / computed models (deterministic, no LLM).
# ---------------------------------------------------------------------------


class ClaimValidation(BaseModel):
    claim_id: str
    badge: str  # VERIFIED | INFERRED | DISPUTED | MISSING | REJECTED
    notes: List[str] = []


class CounterfactualScore(BaseModel):
    temporal_consistency: float
    topology_consistency: float
    anomaly_coverage: float
    evidence_strength: float
    contradiction_penalty: float
    score: float
