"""Investigator agent.

Responsibility: build the shared evidence picture and propose competing
hypotheses. It NEVER decides the final root cause. It also fetches additional
evidence when the court grants a subpoena (deterministic retrieval from the
store, so returned evidence is always machine-verifiable).
"""

from __future__ import annotations

from typing import Dict, List, Optional

from app.agents.common import format_evidence, format_topology
from app.llm import generate_structured
from app.schemas import Evidence, InvestigatorOutput, Topology

SYSTEM = """You are the INVESTIGATOR in an incident courtroom.
Your job is to organise machine-verifiable evidence and propose competing root-cause
hypotheses. You DO NOT pick a winner and you NEVER invent evidence, values, or IDs.

Rules:
- Detect anomalies strictly from the provided evidence; every anomaly must cite real evidence IDs.
- List genuine data gaps (signals you would want but were not provided).
- Propose exactly THREE distinct, competing hypotheses (H-01, H-02, H-03) that a
  prosecutor could argue independently. They must be meaningfully different
  candidate causes, not variations of one story. Avoid anchoring on the first
  plausible explanation.
- Keep each hypothesis to one clear causal statement."""


def investigate(
    ledger: Dict[str, Evidence],
    topology: Topology,
    incident_summary: str,
    anomaly_hints: Optional[List[dict]] = None,
) -> InvestigatorOutput:
    hints_block = ""
    if anomaly_hints:
        lines = []
        for h in anomaly_hints[:8]:
            lines.append(
                f"- {h.get('service')} {h.get('level')} ×{h.get('count')}: "
                f"{h.get('sample')} (ids: {', '.join(h.get('evidence_ids') or [])})"
            )
        hints_block = (
            "\nPRECOMPUTED LOG CLUSTERS (use these to seed multiple distinct anomalies;\n"
            "still cite real evidence IDs from the ledger):\n"
            + "\n".join(lines)
            + "\n"
        )

    user = f"""INCIDENT: {incident_summary}
{hints_block}
SERVICE TOPOLOGY:
{format_topology(topology)}

ADMITTED EVIDENCE:
{format_evidence(ledger)}

Produce the investigator report: a short incident_summary, anomalies (each citing
real evidence IDs — prefer several anomalies covering different services/clusters
when the precomputed clusters show multiple hotspots), data_gaps, and exactly
three competing hypotheses."""

    return generate_structured(
        system_prompt=SYSTEM,
        user_prompt=user,
        schema=InvestigatorOutput,
        temperature=0.5,
    )
