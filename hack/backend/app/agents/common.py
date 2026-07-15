"""Shared prompt-formatting helpers for the agent roles."""

from __future__ import annotations

from typing import Dict, Iterable

from app.schemas import Evidence, Topology


def format_evidence(ledger: Dict[str, Evidence]) -> str:
    lines = []
    for e in sorted(ledger.values(), key=lambda x: x.timestamp):
        lines.append(
            f"- {e.id} [{e.type}/{e.reliability}] {e.timestamp} "
            f"{e.source}.{e.signal} = {e.value} {e.unit} :: {e.description}"
        )
    return "\n".join(lines)


def format_topology(topology: Topology) -> str:
    svc = ", ".join(f"{s.id} ({s.tier})" for s in topology.services)
    deps = "\n".join(
        f"  {d.source} -> {d.target}  (\"{d.source} calls/depends on {d.target}\")"
        for d in topology.dependencies
    )
    return f"Services: {svc}\nDependencies:\n{deps}"


def format_id_list(items: Iterable[str]) -> str:
    items = list(items)
    return ", ".join(items) if items else "(none)"
