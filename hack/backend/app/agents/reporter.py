"""Reporter: synthesises the final incident report after all trials conclude.

Uses the compared verdicts to produce a concrete remediation plan. Still bound
to the evidence: it must reference the winning hypothesis and its causal chain.
"""

from __future__ import annotations

from typing import Dict, List

from app.agents.common import format_evidence
from app.llm import generate_structured
from app.schemas import Evidence, RemediationReport, Verdict

SYSTEM = """You are the COURT CLERK writing the final incident report.
Summarise the outcome of the trials into an actionable, evidence-bound report.

Rules:
- primary_cause reflects the strongest verdict (CONFIRMED or PROBABLE). If none, say the
  investigation is inconclusive and recommend what evidence to gather.
- causal_chain is the ordered failure propagation for the leading hypothesis.
- contributing_factors are secondary amplifiers (e.g. retries), not the initiating cause.
- not_supported lists hypotheses that were REJECTED.
- Give immediate_remediation and preventive_controls as concrete steps."""


def _fmt_verdicts(verdicts: List[Verdict]) -> str:
    return "\n".join(
        f"- {v.hypothesis_id}: {v.verdict} (band {v.confidence_band}) — {v.reasoning} "
        f"[action: {v.recommended_action}]"
        for v in verdicts
    )


def report(verdicts: List[Verdict], ledger: Dict[str, Evidence]) -> RemediationReport:
    user = f"""TRIAL OUTCOMES:
{_fmt_verdicts(verdicts)}

FULL EVIDENCE LEDGER:
{format_evidence(ledger)}

Write the final incident report."""

    return generate_structured(
        system_prompt=SYSTEM,
        user_prompt=user,
        schema=RemediationReport,
        temperature=0.3,
    )
