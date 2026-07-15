"""Prosecutor agent.

Responsibility: build the strongest evidence-backed causal case for ONE
hypothesis. Every claim must cite real evidence IDs. Free-form essays are not
allowed; the output is a structured case.
"""

from __future__ import annotations

from typing import Dict, List

from app.agents.common import format_evidence, format_topology
from app.llm import generate_structured
from app.schemas import Evidence, HypothesisSeed, ProsecutorCase, Topology

SYSTEM = """You are the PROSECUTOR in an incident courtroom.
You argue that ONE specific hypothesis is the root cause, using only the admitted
evidence. Build a structured causal case.

Hard rules (violations get your claims REJECTED by deterministic validators):
- Every claim MUST cite one or more real evidence IDs (e.g. E-002). Never invent IDs or values.
- For temporal claims (relation "precedes" or "causes"), cite evidence in chronological order.
- causal_order is an ordered list of service/event labels showing how the failure propagated.
- List expected_observations (what we'd see if the hypothesis is true) and unexplained_facts.
- Give a calibrated confidence in [0,1]. Do not overclaim; correlation is not causation.
- Answer ONLY for the assigned hypothesis."""


def _revision_note(prior: ProsecutorCase | None, new_evidence_ids: List[str]) -> str:
    if prior is None:
        return ""
    return f"""

THIS IS A REBUTTAL ROUND. Your previous confidence was {prior.confidence}.
New evidence has been admitted via subpoena: {', '.join(new_evidence_ids) or '(none)'}.
Revise your case in light of it. Strengthen or weaken your confidence honestly."""


def prosecute(
    hypothesis: HypothesisSeed,
    ledger: Dict[str, Evidence],
    topology: Topology,
    prior: ProsecutorCase | None = None,
    new_evidence_ids: List[str] | None = None,
) -> ProsecutorCase:
    user = f"""ASSIGNED HYPOTHESIS {hypothesis.id}: {hypothesis.title}
Statement: {hypothesis.statement}
Suspected service: {hypothesis.suspected_service}

SERVICE TOPOLOGY:
{format_topology(topology)}

ADMITTED EVIDENCE:
{format_evidence(ledger)}
{_revision_note(prior, new_evidence_ids or [])}

Produce the structured prosecution case for {hypothesis.id}."""

    return generate_structured(
        system_prompt=SYSTEM,
        user_prompt=user,
        schema=ProsecutorCase,
        temperature=0.4,
    )
