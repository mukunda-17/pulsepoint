"""Map Splunk search results into Incident Courtroom Evidence.

Pulls recent application logs from Splunk and builds the same shapes the
orchestrator expects: ledger, topology, incident meta, and window.
"""

from __future__ import annotations

import os
import re
import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from app.schemas import (
    DependencyEdge,
    Evidence,
    IncidentWindow,
    ServiceNode,
    Topology,
)
from app import splunk_client

SOURCETYPE = "app:application"

# Services emitted by log_generator.py
SERVICES = [
    "gateway",
    "payment-service",
    "payment-db",
    "auth-service",
    "inventory-service",
]

TOPOLOGY = Topology(
    services=[
        ServiceNode(id="gateway", label="API Gateway", tier="edge"),
        ServiceNode(id="auth-service", label="Auth Service", tier="app"),
        ServiceNode(id="payment-service", label="Payment Service", tier="app"),
        ServiceNode(id="inventory-service", label="Inventory Service", tier="app"),
        ServiceNode(id="payment-db", label="Payment DB", tier="data"),
    ],
    dependencies=[
        DependencyEdge(source="gateway", target="auth-service"),
        DependencyEdge(source="gateway", target="payment-service"),
        DependencyEdge(source="gateway", target="inventory-service"),
        DependencyEdge(source="payment-service", target="payment-db"),
    ],
)

_RAW_LINE_RE = re.compile(
    r"^(?P<ts>\S+)\s+(?P<level>INFO|WARN|ERROR|DEBUG|CRITICAL)\s+"
    r"(?P<service>\S+)\s+(?P<message>.+)$"
)


def _earliest() -> str:
    return os.getenv("SPLUNK_EARLIEST", "-15m")


def _latest() -> str:
    return os.getenv("SPLUNK_LATEST", "now")


def _parse_raw_line(raw: str) -> Optional[Dict[str, str]]:
    m = _RAW_LINE_RE.match(raw.strip())
    if not m:
        return None
    return m.groupdict()


def _maybe_json_event(raw: str) -> Dict[str, Any]:
    raw = raw.strip()
    if not raw.startswith("{"):
        return {}
    try:
        import json

        data = json.loads(raw)
        if isinstance(data, dict):
            # HEC sometimes nests under "event"
            inner = data.get("event")
            if isinstance(inner, dict):
                return inner
            return data
    except Exception:
        return {}
    return {}


def _row_fields(row: Dict[str, Any]) -> Dict[str, str]:
    """Normalize a Splunk result row into level/service/message/timestamp."""
    raw = str(row.get("raw") or row.get("event.raw") or row.get("_raw") or "")
    from_json = _maybe_json_event(raw)

    # Prefer structured HEC event fields when present
    level = str(
        row.get("level")
        or row.get("event.level")
        or from_json.get("level")
        or ""
    ).upper()
    service = str(
        row.get("service")
        or row.get("event.service")
        or from_json.get("service")
        or row.get("source")
        or ""
    )
    message = str(
        row.get("message")
        or row.get("event.message")
        or from_json.get("message")
        or ""
    )
    if from_json.get("raw") and not raw.startswith("{"):
        raw = str(from_json.get("raw"))
    elif from_json.get("raw"):
        raw = str(from_json.get("raw"))

    if raw and (not level or not service or not message):
        parsed = _parse_raw_line(raw if not raw.startswith("{") else str(from_json.get("raw") or ""))
        if parsed:
            level = level or parsed["level"]
            service = service or parsed["service"]
            message = message or parsed["message"]
            ts = parsed["ts"]
        else:
            ts = str(row.get("_time") or "")
    else:
        ts = str(row.get("_time") or "")

    # Splunk _time is often "2026-07-14 10:12:01.000 UTC" or ISO
    if ts and "T" not in ts and ts.endswith(" UTC"):
        try:
            dt = datetime.strptime(ts.replace(" UTC", ""), "%Y-%m-%d %H:%M:%S.%f")
            ts = dt.replace(tzinfo=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        except ValueError:
            try:
                dt = datetime.strptime(ts.replace(" UTC", ""), "%Y-%m-%d %H:%M:%S")
                ts = dt.replace(tzinfo=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            except ValueError:
                pass
    elif ts and not ts.endswith("Z") and "T" in ts:
        # already ISO-ish
        if "+" in ts or ts.endswith("Z"):
            pass
        else:
            ts = ts.replace(" ", "T")
            if not ts.endswith("Z"):
                ts = ts + "Z" if len(ts) >= 19 else ts

    if not ts:
        ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    if not service:
        service = "unknown"
    if not level:
        level = "INFO"
    if not message:
        message = raw or "(empty)"

    return {
        "timestamp": ts,
        "level": level,
        "service": service,
        "message": message,
        "raw": raw or f"{ts} {level} {service} {message}",
    }


def _row_to_evidence(row: Dict[str, Any], idx: int) -> Evidence:
    fields = _row_fields(row)
    bkt = str(row.get("_bkt") or "")
    cd = str(row.get("_cd") or "")
    raw_ref = f"splunk:{bkt}:{cd}" if (bkt or cd) else f"splunk:row:{idx}"

    return Evidence(
        id=f"SPL-{idx:04d}",
        type="log",
        source=fields["service"],
        timestamp=fields["timestamp"],
        signal=fields["level"].lower(),
        value=fields["message"],
        unit="event",
        reliability="direct",
        raw_reference=raw_ref,
        description=fields["raw"],
        sealed=False,
        unlock_keywords=[],
    )


def _build_window(evidence: List[Evidence]) -> IncidentWindow:
    if not evidence:
        now = datetime.now(timezone.utc)
        end = now.strftime("%Y-%m-%dT%H:%M:%SZ")
        # rough 15m earlier
        start_ts = now.timestamp() - 15 * 60
        start = datetime.fromtimestamp(start_ts, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        return IncidentWindow(start=start, end=end)

    times = sorted(e.timestamp for e in evidence)
    return IncidentWindow(start=times[0], end=times[-1])


def _build_meta(evidence: List[Evidence], window: IncidentWindow) -> dict:
    error_count = sum(1 for e in evidence if str(e.signal).upper() == "ERROR" or e.signal == "error")
    warn_count = sum(1 for e in evidence if str(e.signal).upper() == "WARN" or e.signal == "warn")
    services = sorted({e.source for e in evidence})
    summary = (
        f"Live Splunk application logs from {window.start} to {window.end}. "
        f"{len(evidence)} events across {len(services)} services "
        f"({error_count} ERROR, {warn_count} WARN)."
    )
    if error_count:
        sample_errors = [
            f"{e.source}: {e.value}"
            for e in evidence
            if str(e.signal).lower() == "error"
        ][:3]
        if sample_errors:
            summary += " Sample errors: " + "; ".join(sample_errors) + "."

    return {
        "id": f"INC-SPLUNK-{window.start[:10].replace('-', '')}",
        "title": "Live Splunk application-log incident",
        "summary": summary,
        "severity": "SEV-2" if error_count else "SEV-3",
        "evidence_source": "splunk",
        "evidence_categories": [
            {"key": "logs", "label": "Application logs", "available": True},
            {"key": "topology", "label": "Service topology", "available": True},
            {"key": "metrics", "label": "Metrics", "available": False},
            {"key": "config", "label": "Configuration changes", "available": False},
            {"key": "alerts", "label": "Alerts", "available": False},
        ],
    }


def fetch_logs(
    earliest: Optional[str] = None,
    latest: Optional[str] = None,
    count: int = 200,
    extra_filter: str = "",
) -> List[Dict[str, Any]]:
    index = splunk_client.default_index()
    filt = f" {extra_filter.strip()}" if extra_filter.strip() else ""
    query = f"index={index} sourcetype={SOURCETYPE}{filt} | sort 0 _time | head {count}"
    rows = splunk_client.search(
        query,
        earliest=earliest or _earliest(),
        latest=latest or _latest(),
        count=count,
    )
    # Indexing delay: one short retry if empty
    if not rows:
        time.sleep(3)
        rows = splunk_client.search(
            query,
            earliest=earliest or _earliest(),
            latest=latest or _latest(),
            count=count,
        )
    return rows


def load_case(
    earliest: Optional[str] = None,
    latest: Optional[str] = None,
    count: int = 200,
) -> Tuple[Dict[str, Evidence], Topology, dict, IncidentWindow, int]:
    """Return (ledger, topology, meta, window, total_evidence).

    All fetched events are admitted initially (no sealed set). Subpoenas
    re-query Splunk for additional ERROR/WARN events.
    """
    rows = fetch_logs(earliest=earliest, latest=latest, count=count)
    if not rows:
        raise RuntimeError(
            "No Splunk events found. Start log_generator.py with HEC configured "
            f"and confirm index={splunk_client.default_index()} has recent data "
            f"(earliest={earliest or _earliest()})."
        )

    ledger: Dict[str, Evidence] = {}
    for i, row in enumerate(rows, start=1):
        ev = _row_to_evidence(row, i)
        ledger[ev.id] = ev

    evidence_list = list(ledger.values())
    window = _build_window(evidence_list)
    meta = _build_meta(evidence_list, window)
    return ledger, TOPOLOGY, meta, window, len(ledger)


def subpoena_logs(
    requested: List[dict],
    already: set[str],
    next_id_start: int,
) -> List[Tuple[Evidence, str]]:
    """Run narrower Splunk searches from defence requests; return new evidence."""
    granted: List[Tuple[Evidence, str]] = []
    idx = next_id_start

    for req in requested:
        metric = str(req.get("metric") or "")
        reason = str(req.get("reason") or "")
        from_time = str(req.get("from_time") or _earliest())
        to_time = str(req.get("to_time") or _latest())
        hay = f"{metric} {reason}".lower()

        # Infer service name from request text
        service = ""
        for svc in SERVICES:
            if svc.lower() in hay or svc.replace("-", " ").lower() in hay:
                service = svc
                break

        parts = ["(level=ERROR OR level=WARN OR level=error OR level=warn)"]
        if service:
            parts.append(f'(service="{service}" OR source="{service}")')
        # Also match message keywords from metric
        keywords = [w for w in re.split(r"[^a-zA-Z0-9_-]+", metric) if len(w) > 3][:3]
        if keywords and not service:
            kw_or = " OR ".join(f'*{k}*' for k in keywords)
            parts.append(f"({kw_or})")

        extra = " ".join(parts)
        try:
            rows = fetch_logs(
                earliest=from_time if from_time else _earliest(),
                latest=to_time if to_time else _latest(),
                count=50,
                extra_filter=extra,
            )
        except Exception:
            continue

        for row in rows:
            ev = _row_to_evidence(row, idx)
            dup_key = ev.raw_reference or ev.description
            if ev.id in already or dup_key in already:
                continue
            already.add(ev.id)
            already.add(dup_key)
            granted.append((ev, reason or metric))
            idx += 1
            if len(granted) >= 10:
                return granted

    return granted
