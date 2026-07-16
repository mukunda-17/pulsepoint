"""Deterministic state machine that runs the courtroom and streams events.

Flow (per the plan):
  Investigator -> 3 hypotheses -> for each hypothesis:
    Prosecutor -> validators -> Defence -> subpoena/fetch -> 1 rebuttal round -> Judge
  -> compare verdicts -> remediation report.

Evidence can come from the synthetic store (data/incident.py) or live Splunk
logs (EVIDENCE_SOURCE=splunk). Debate is capped at 1 initial round + 1 rebuttal.
LLM calls are offloaded to threads so the async generator can stream SSE.
"""

from __future__ import annotations

import asyncio
import os
from typing import AsyncGenerator, Dict, List, Tuple

from dotenv import load_dotenv

from app.agents import defence as defence_agent
from app.agents import investigator as investigator_agent
from app.agents import judge as judge_agent
from app.agents import prosecutor as prosecutor_agent
from app.agents import reporter as reporter_agent
from app.llm import model_name
from app.schemas import (
    DefenceOutput,
    Evidence,
    HypothesisSeed,
    IncidentWindow,
    ProsecutorCase,
    Topology,
    Verdict,
)
from app.validators import (
    build_graph,
    counterfactual_score,
    evidence_completeness,
    objection_has_merit,
    validate_claims,
)
from data import incident as inc

load_dotenv()

Event = Dict[str, object]


def evidence_source() -> str:
    return os.getenv("EVIDENCE_SOURCE", "synthetic").strip().lower()


def _evidence_public(e: Evidence) -> dict:
    return {
        "id": e.id,
        "type": e.type,
        "source": e.source,
        "timestamp": e.timestamp,
        "signal": e.signal,
        "value": e.value,
        "unit": e.unit,
        "reliability": e.reliability,
        "raw_reference": e.raw_reference,
        "description": e.description,
    }


def _match_subpoena(
    requested: List[dict],
    sealed: Dict[str, Evidence],
    already: set[str],
) -> List[Tuple[Evidence, str]]:
    """Return (evidence, reason) for sealed items unlocked by the requests."""
    granted: List[Tuple[Evidence, str]] = []
    haystacks = [
        (f"{r.get('metric','')} {r.get('reason','')}".lower(), r) for r in requested
    ]
    for eid, ev in sealed.items():
        if eid in already:
            continue
        for text, req in haystacks:
            if any(kw.lower() in text for kw in ev.unlock_keywords):
                granted.append((ev, req.get("reason", req.get("metric", ""))))
                break
    return granted


def _load_case() -> Tuple[
    Dict[str, Evidence],
    Dict[str, Evidence],
    Topology,
    dict,
    IncidentWindow,
    int,
    str,
]:
    """Return ledger, sealed, topology, meta, window, total_evidence, source."""
    source = evidence_source()
    if source == "splunk":
        from app import evidence_from_splunk as splunk_ev

        ledger, topology, meta, window, total = splunk_ev.load_case()
        return ledger, {}, topology, meta, window, total, "splunk"

    ledger = dict(inc.initial_evidence())
    sealed = dict(inc.sealed_evidence())
    return (
        ledger,
        sealed,
        inc.TOPOLOGY,
        inc.INCIDENT_META,
        inc.INCIDENT_WINDOW,
        len(inc.EVIDENCE),
        "synthetic",
    )


def get_case_preview() -> dict:
    """Used by GET /api/case — cheap preview without running agents."""
    source = evidence_source()
    if source == "splunk":
        from app import evidence_from_splunk as splunk_ev
        from app import splunk_client

        if not splunk_client.is_configured():
            raise RuntimeError(
                "EVIDENCE_SOURCE=splunk but SPLUNK_HOST / SPLUNK_TOKEN are missing."
            )
        ledger, topology, meta, window, total = splunk_ev.load_case()
        return {
            "incident": meta,
            "incident_window": window.model_dump(),
            "topology": topology.model_dump(),
            "initial_evidence_count": len(ledger),
            "total_evidence_count": total,
            "evidence_source": "splunk",
            "anomaly_hints": meta.get("anomaly_hints", []),
        }

    return {
        "incident": inc.INCIDENT_META,
        "incident_window": inc.INCIDENT_WINDOW.model_dump(),
        "topology": inc.TOPOLOGY.model_dump(),
        "initial_evidence_count": len(inc.initial_evidence()),
        "total_evidence_count": len(inc.EVIDENCE),
        "evidence_source": "synthetic",
    }


async def run_courtroom() -> AsyncGenerator[Event, None]:
    ledger, sealed, topology, meta, window, total_evidence, source = _load_case()
    unlocked: set[str] = set()
    # For Splunk subpoena dedupe, track raw refs as well as evidence ids.
    seen_refs: set[str] = {e.id for e in ledger.values()}
    for e in ledger.values():
        if e.raw_reference:
            seen_refs.add(e.raw_reference)
        if e.description:
            seen_refs.add(e.description)
    graph = build_graph(topology)

    yield {
        "event": "run_started",
        "data": {
            "model": model_name(),
            "incident": meta,
            "topology": topology.model_dump(),
            "incident_window": window.model_dump(),
            "total_evidence": total_evidence,
            "evidence_source": source,
        },
    }

    # --- Phase 1: Investigator -------------------------------------------
    yield {"event": "phase", "data": {"phase": "investigation", "label": "Collecting evidence and detecting anomalies"}}

    yield {
        "event": "evidence_admitted",
        "data": {
            "reason": "Initial telemetry admitted",
            "evidence": [_evidence_public(e) for e in ledger.values()],
        },
    }

    inv = await asyncio.to_thread(
        investigator_agent.investigate,
        ledger,
        topology,
        meta["summary"],
        meta.get("anomaly_hints"),
    )
    anomaly_evidence_ids = [a.evidence_ids for a in inv.anomalies]

    yield {
        "event": "investigator_result",
        "data": {
            "incident_summary": inv.incident_summary,
            "anomalies": [a.model_dump() for a in inv.anomalies],
            "data_gaps": inv.data_gaps,
        },
    }
    yield {
        "event": "hypotheses",
        "data": {"hypotheses": [h.model_dump() for h in inv.hypotheses]},
    }

    verdicts: List[Verdict] = []
    comparison_rows: List[dict] = []

    # --- Phase 2: Per-hypothesis trials ----------------------------------
    for hypothesis in inv.hypotheses[:3]:
        async for ev in _run_trial(
            hypothesis,
            ledger,
            sealed,
            unlocked,
            seen_refs,
            graph,
            anomaly_evidence_ids,
            total_evidence,
            verdicts,
            comparison_rows,
            topology,
            source,
        ):
            yield ev
            # Keep total_evidence in sync if Splunk subpoenas add items
            total_evidence = max(total_evidence, len(ledger))

    # --- Phase 3: Compare + report ---------------------------------------
    yield {
        "event": "comparison",
        "data": {"rows": comparison_rows},
    }

    yield {"event": "phase", "data": {"phase": "report", "label": "Drafting investigation result and remediation"}}
    remediation = await asyncio.to_thread(reporter_agent.report, verdicts, ledger)
    yield {"event": "remediation", "data": remediation.model_dump()}

    yield {"event": "done", "data": {"verdicts": [v.model_dump() for v in verdicts]}}


async def _run_trial(
    hypothesis: HypothesisSeed,
    ledger: Dict[str, Evidence],
    sealed: Dict[str, Evidence],
    unlocked: set[str],
    seen_refs: set[str],
    graph,
    anomaly_evidence_ids: List[List[str]],
    total_evidence: int,
    verdicts: List[Verdict],
    comparison_rows: List[dict],
    topology: Topology,
    source: str,
) -> AsyncGenerator[Event, None]:
    yield {
        "event": "trial_start",
        "data": {"hypothesis": hypothesis.model_dump()},
    }

    # Round 1: prosecution
    case: ProsecutorCase = await asyncio.to_thread(
        prosecutor_agent.prosecute, hypothesis, ledger, topology
    )
    validations = validate_claims(case, ledger, graph)
    yield {
        "event": "prosecutor_case",
        "data": {
            "round": 1,
            "hypothesis_id": hypothesis.id,
            "case": case.model_dump(),
            "validations": [v.model_dump() for v in validations],
        },
    }

    # Round 1: defence
    defence: DefenceOutput = await asyncio.to_thread(
        defence_agent.defend, case, ledger, topology
    )
    yield {
        "event": "defence_case",
        "data": {
            "round": 1,
            "hypothesis_id": hypothesis.id,
            "defence": defence.model_dump(),
        },
    }
    yield {
        "event": "confidence_update",
        "data": {
            "hypothesis_id": hypothesis.id,
            "round": 1,
            "prosecution": round(case.confidence, 3),
            "defence": round(defence.confidence, 3),
        },
    }

    # Subpoena: sealed keyword unlock (synthetic) or Splunk re-query
    requested = [r.model_dump() for r in defence.requested_evidence]
    if source == "splunk":
        from app import evidence_from_splunk as splunk_ev

        next_id = len(ledger) + 1
        granted = await asyncio.to_thread(
            splunk_ev.subpoena_logs, requested, seen_refs, next_id
        )
    else:
        granted = _match_subpoena(requested, sealed, unlocked)

    new_ids: List[str] = []
    for i, (ev, reason) in enumerate(granted, start=1):
        cr_id = f"CR-{hypothesis.id}-{i:02d}"
        yield {
            "event": "subpoena_request",
            "data": {
                "id": cr_id,
                "hypothesis_id": hypothesis.id,
                "query": f"Fetch {ev.signal} from {ev.source}",
                "reason": reason,
                "status": "granted",
            },
        }
        ledger[ev.id] = ev
        unlocked.add(ev.id)
        new_ids.append(ev.id)
        yield {
            "event": "subpoena_granted",
            "data": {
                "id": cr_id,
                "hypothesis_id": hypothesis.id,
                "evidence": _evidence_public(ev),
            },
        }
        yield {
            "event": "evidence_admitted",
            "data": {
                "reason": f"Admitted via subpoena {cr_id}",
                "evidence": [_evidence_public(ev)],
            },
        }

    # Round 2 (rebuttal) only if new evidence arrived.
    if new_ids:
        yield {"event": "phase", "data": {"phase": "rebuttal", "label": f"Revising {hypothesis.id} with additional evidence"}}
        case2 = await asyncio.to_thread(
            prosecutor_agent.prosecute, hypothesis, ledger, topology, case, new_ids
        )
        validations = validate_claims(case2, ledger, graph)
        yield {
            "event": "prosecutor_case",
            "data": {
                "round": 2,
                "hypothesis_id": hypothesis.id,
                "case": case2.model_dump(),
                "validations": [v.model_dump() for v in validations],
            },
        }
        defence2 = await asyncio.to_thread(
            defence_agent.defend, case2, ledger, topology, defence, new_ids
        )
        yield {
            "event": "defence_case",
            "data": {
                "round": 2,
                "hypothesis_id": hypothesis.id,
                "defence": defence2.model_dump(),
            },
        }
        yield {
            "event": "confidence_update",
            "data": {
                "hypothesis_id": hypothesis.id,
                "round": 2,
                "prosecution": round(case2.confidence, 3),
                "defence": round(defence2.confidence, 3),
            },
        }
        case, defence = case2, defence2

    # Judge
    score = counterfactual_score(
        case, validations, defence, ledger, anomaly_evidence_ids, graph
    )
    completeness = evidence_completeness(ledger, max(total_evidence, len(ledger)))
    yield {
        "event": "counterfactual_score",
        "data": {"hypothesis_id": hypothesis.id, **score.model_dump()},
    }

    verdict = await asyncio.to_thread(
        judge_agent.judge, case, defence, validations, score, ledger, completeness
    )
    verdicts.append(verdict)

    merit_objections = [
        o.id for o in defence.objections if objection_has_merit(o.evidence_ids, ledger)
    ]
    yield {
        "event": "verdict",
        "data": {
            "verdict": verdict.model_dump(),
            "counterfactual_score": score.model_dump(),
            "evidence_completeness": completeness,
            "meritorious_objection_ids": merit_objections,
        },
    }

    comparison_rows.append(
        {
            "hypothesis_id": hypothesis.id,
            "title": hypothesis.title,
            "verdict": verdict.verdict,
            "confidence_band": verdict.confidence_band,
            "support": len(verdict.supporting_claim_ids),
            "contradictions": len(verdict.sustained_objection_ids),
            "counterfactual_impact": score.score,
        }
    )

    yield {"event": "trial_end", "data": {"hypothesis_id": hypothesis.id}}
