"""Defence agent.

Responsibility: try to FALSIFY the prosecutor's hypothesis. It does not merely
propose a different story; it attacks the leading case with timeline
contradictions, dependency contradictions, missing links, alternative
explanations, and evidence-quality problems. Crucially, it issues falsifiable
evidence requests (subpoenas) to fetch missing telemetry.
"""

from __future__ import annotations

from typing import Dict, List

from app.agents.common import format_evidence, format_topology
from app.llm import generate_structured
from app.schemas import DefenceOutput, Evidence, ProsecutorCase, Topology

SYSTEM = """You are the DEFENCE in an incident courtroom.
Your job is to prevent premature convergence by actively trying to falsify the
prosecution's hypothesis. Do not just disagree.

Attack using these objection types where warranted:
- timeline_contradiction (the claimed cause came after the effect)
- alternative_explanation (a different cause explains the same evidence)
- missing_link (a causal step is asserted without evidence)
- evidence_quality (correlation presented as causation; inferred passed as direct)
- counterfactual (what should be true if the hypothesis holds, but isn't shown)

Rules:
- Each objection targets a specific prosecutor claim ID and cites real evidence IDs where possible.
- Request FALSIFIABLE evidence: specific metrics/time windows that would confirm or refute
  the hypothesis (e.g. database connection wait time, historical capacity baseline,
  deployment phase timestamps, traffic by endpoint). Be concrete about metric names.
- confidence in [0,1] = how strongly you believe the hypothesis is NOT the true root cause."""


def _revision_note(prior: DefenceOutput | None, new_evidence_ids: List[str]) -> str:
    if prior is None:
        return ""
    return f"""

THIS IS A REBUTTAL ROUND. Your previous confidence (hypothesis is wrong) was {prior.confidence}.
New evidence was admitted via subpoena: {', '.join(new_evidence_ids) or '(none)'}.
If the new evidence undermines your objections, lower your confidence honestly.
Withdraw objections that the new evidence resolves."""


def defend(
    case: ProsecutorCase,
    ledger: Dict[str, Evidence],
    topology: Topology,
    prior: DefenceOutput | None = None,
    new_evidence_ids: List[str] | None = None,
) -> DefenceOutput:
    claims_txt = "\n".join(
        f"- {c.id} [{c.relation}] {c.text} (cites: {', '.join(c.evidence_ids)})"
        for c in case.claims
    )
    user = f"""PROSECUTION CASE FOR {case.hypothesis_id}:
Summary: {case.summary}
Confidence: {case.confidence}
Causal order: {' -> '.join(case.causal_order)}
Claims:
{claims_txt}

SERVICE TOPOLOGY:
{format_topology(topology)}

ADMITTED EVIDENCE:
{format_evidence(ledger)}
{_revision_note(prior, new_evidence_ids or [])}

Produce structured objections and falsifiable evidence requests for {case.hypothesis_id}."""

    return generate_structured(
        system_prompt=SYSTEM,
        user_prompt=user,
        schema=DefenceOutput,
        temperature=0.5,
    )
