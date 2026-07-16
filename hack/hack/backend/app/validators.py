"""Deterministic checks that make the courtroom credible.

None of these call the LLM. They enforce the evidence protocol:
  - Every cited evidence ID must exist in the ledger.
  - Temporal claims must respect timestamp ordering.
  - Causal edges must be plausible in the service topology.
  - A counterfactual *evidence score* summarises case strength (NOT a proof).
"""

from __future__ import annotations

from datetime import datetime
from typing import Dict, List

import networkx as nx

from app.schemas import (
    ClaimValidation,
    CounterfactualScore,
    DefenceOutput,
    Evidence,
    ProsecutorCase,
    Topology,
)

_TEMPORAL_RELATIONS = {"precedes", "causes"}


def _parse_ts(ts: str) -> datetime:
    return datetime.fromisoformat(ts.replace("Z", "+00:00"))


def build_graph(topology: Topology) -> nx.DiGraph:
    g = nx.DiGraph()
    for node in topology.services:
        g.add_node(node.id, label=node.label, tier=node.tier)
    for edge in topology.dependencies:
        g.add_edge(edge.source, edge.target)
    return g


def _service_of(evidence_ids: List[str], ledger: Dict[str, Evidence]) -> List[str]:
    return [ledger[eid].source for eid in evidence_ids if eid in ledger]


def validate_claims(
    case: ProsecutorCase,
    ledger: Dict[str, Evidence],
    graph: nx.DiGraph,
    sustained_claim_ids: set[str] | None = None,
) -> List[ClaimValidation]:
    """Assign an evidence badge to each prosecutor claim."""
    sustained_claim_ids = sustained_claim_ids or set()
    results: List[ClaimValidation] = []

    for claim in case.claims:
        notes: List[str] = []
        missing = [eid for eid in claim.evidence_ids if eid not in ledger]

        if not claim.evidence_ids:
            results.append(
                ClaimValidation(
                    claim_id=claim.id,
                    badge="REJECTED",
                    notes=["Claim cites no evidence."],
                )
            )
            continue

        if missing:
            results.append(
                ClaimValidation(
                    claim_id=claim.id,
                    badge="MISSING",
                    notes=[f"Cited evidence not in ledger: {', '.join(missing)}"],
                )
            )
            continue

        cited = [ledger[eid] for eid in claim.evidence_ids]

        # Timeline check for temporal relations.
        timeline_ok = True
        if claim.relation in _TEMPORAL_RELATIONS and len(cited) >= 2:
            times = [_parse_ts(e.timestamp) for e in cited]
            for earlier, later in zip(times, times[1:]):
                if earlier > later:
                    timeline_ok = False
                    break
            if not timeline_ok:
                notes.append(
                    "Timeline violation: cited cause occurs after the claimed effect."
                )

        # Topology check across services referenced by the claim.
        services = [s for s in _service_of(claim.evidence_ids, ledger)]
        topology_ok = True
        uniq = list(dict.fromkeys(services))
        for a, b in zip(uniq, uniq[1:]):
            if a == b or a not in graph or b not in graph:
                continue
            if not (nx.has_path(graph, a, b) or nx.has_path(graph, b, a)):
                topology_ok = False
                notes.append(
                    f"Topology violation: {a} and {b} are not on a shared dependency path."
                )
                break

        if not timeline_ok or not topology_ok:
            badge = "REJECTED"
        elif claim.id in sustained_claim_ids:
            badge = "DISPUTED"
            notes.append("A sustained objection targets this claim.")
        elif all(e.reliability == "direct" for e in cited):
            badge = "VERIFIED"
        else:
            badge = "INFERRED"
            notes.append("Supported partly by inferred (non-direct) evidence.")

        results.append(ClaimValidation(claim_id=claim.id, badge=badge, notes=notes))

    return results


def objection_has_merit(objection_evidence_ids: List[str], ledger: Dict[str, Evidence]) -> bool:
    """An objection has merit if it cites at least one real evidence item."""
    return any(eid in ledger for eid in objection_evidence_ids)


def counterfactual_score(
    case: ProsecutorCase,
    validations: List[ClaimValidation],
    defence: DefenceOutput,
    ledger: Dict[str, Evidence],
    anomaly_evidence_ids: List[List[str]],
    graph: nx.DiGraph,
) -> CounterfactualScore:
    """Weighted counterfactual *evidence* score (not a formal causal proof)."""
    n_claims = max(len(case.claims), 1)

    rejected = sum(1 for v in validations if v.badge == "REJECTED")
    temporal_consistency = 1.0 - (rejected / n_claims)

    # Topology consistency over the case's causal_order services.
    order = [s for s in case.causal_order]
    pairs = list(zip(order, order[1:]))
    if pairs:
        ok = 0
        for a, b in pairs:
            if a in graph and b in graph and (
                nx.has_path(graph, a, b) or nx.has_path(graph, b, a)
            ):
                ok += 1
        topology_consistency = ok / len(pairs)
    else:
        topology_consistency = 0.5

    verified = sum(1 for v in validations if v.badge == "VERIFIED")
    inferred = sum(1 for v in validations if v.badge == "INFERRED")
    evidence_strength = (verified + 0.5 * inferred) / n_claims

    # Anomaly coverage: fraction of anomalies whose evidence the case cites.
    cited = {eid for c in case.claims for eid in c.evidence_ids}
    if anomaly_evidence_ids:
        covered = sum(
            1 for ids in anomaly_evidence_ids if cited.intersection(ids)
        )
        anomaly_coverage = covered / len(anomaly_evidence_ids)
    else:
        anomaly_coverage = 0.5

    merit = sum(
        1 for o in defence.objections if objection_has_merit(o.evidence_ids, ledger)
    )
    contradiction_penalty = min(0.08 * merit, 0.4)

    raw = (
        0.30 * temporal_consistency
        + 0.25 * topology_consistency
        + 0.25 * anomaly_coverage
        + 0.20 * evidence_strength
        - contradiction_penalty
    )
    score = max(0.0, min(1.0, raw))

    return CounterfactualScore(
        temporal_consistency=round(temporal_consistency, 3),
        topology_consistency=round(topology_consistency, 3),
        anomaly_coverage=round(anomaly_coverage, 3),
        evidence_strength=round(evidence_strength, 3),
        contradiction_penalty=round(contradiction_penalty, 3),
        score=round(score, 3),
    )


def evidence_completeness(ledger: Dict[str, Evidence], total_evidence: int) -> float:
    """Fraction of the full evidence corpus currently admitted."""
    if total_evidence <= 0:
        return 1.0
    return round(len(ledger) / total_evidence, 3)
