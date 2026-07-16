"""Judge agent.

Responsibility: evaluate the case against an explicit rubric, NOT vibes. The
Judge receives the evidence ledger, the structured prosecution case, the defence
objections, deterministic validator results, and the counterfactual evidence
score. It may only return one of four verdicts and must give a confidence BAND
(not a fake precise percentage).
"""

from __future__ import annotations

from typing import Dict, List

from app.agents.common import format_evidence
from app.llm import generate_structured
from app.schemas import (
    ClaimValidation,
    CounterfactualScore,
    DefenceOutput,
    Evidence,
    ProsecutorCase,
    Verdict,
)

SYSTEM = """You are the JUDGE in an incident courtroom.
Evaluate the hypothesis against an explicit rubric using only the material provided.

You may return EXACTLY ONE verdict:
- CONFIRMED: strong DIRECT evidence and full causal consistency; no sustained objections.
- PROBABLE: strong circumstantial evidence, minor uncertainty; objections overruled.
- INCONCLUSIVE: multiple explanations remain plausible or key evidence is missing.
- REJECTED: the hypothesis conflicts with the available evidence or timeline.

Rules:
- Reject or discount claims that were flagged REJECTED or MISSING by the validators.
- Decide which objections are sustained vs overruled; list their IDs.
- confidence_band must be High, Medium, or Low. Do NOT output a precise percentage.
- Use the counterfactual evidence score as ONE input, not as proof.
- recommended_action must be a concrete operational step (or "gather more evidence")."""


def _fmt_validations(vals: List[ClaimValidation]) -> str:
    return "\n".join(f"- {v.claim_id}: {v.badge} ({'; '.join(v.notes) or 'ok'})" for v in vals)


def _fmt_objections(defence: DefenceOutput) -> str:
    return "\n".join(
        f"- {o.id} -> targets {o.target_claim_id} [{o.type}]: {o.argument} (cites: {', '.join(o.evidence_ids) or 'none'})"
        for o in defence.objections
    )


def judge(
    case: ProsecutorCase,
    defence: DefenceOutput,
    validations: List[ClaimValidation],
    score: CounterfactualScore,
    ledger: Dict[str, Evidence],
    evidence_completeness: float,
) -> Verdict:
    user = f"""HYPOTHESIS UNDER TRIAL: {case.hypothesis_id}
Prosecution summary: {case.summary}
Prosecution confidence: {case.confidence}
Causal order: {' -> '.join(case.causal_order)}
Unexplained facts: {', '.join(case.unexplained_facts) or 'none'}

DETERMINISTIC CLAIM VALIDATIONS:
{_fmt_validations(validations)}

DEFENCE OBJECTIONS (defence confidence hypothesis is wrong: {defence.confidence}):
{_fmt_objections(defence)}

COUNTERFACTUAL EVIDENCE SCORE: {score.score}
  temporal={score.temporal_consistency}, topology={score.topology_consistency},
  anomaly_coverage={score.anomaly_coverage}, evidence_strength={score.evidence_strength},
  contradiction_penalty={score.contradiction_penalty}
EVIDENCE COMPLETENESS: {evidence_completeness}

ADMITTED EVIDENCE:
{format_evidence(ledger)}

Deliver the verdict for {case.hypothesis_id}."""

    return generate_structured(
        system_prompt=SYSTEM,
        user_prompt=user,
        schema=Verdict,
        temperature=0.2,
    )
