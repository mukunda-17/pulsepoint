"""Synthetic incident telemetry for the demo "database connection-pool" case.

This is the machine-verifiable ground data. Every agent argument must cite
evidence IDs that exist here; deterministic validators check cited values,
timestamps and reliability against this store.

Some evidence items are `sealed=True`: they are NOT admitted up front. They only
enter the ledger after the Defence requests them and the Judge grants a
subpoena (keyword match on `unlock_keywords`). This is the demo's turning point:
the historical capacity baseline and DB wait-time series flip the verdict.

Hidden ground truth timeline (2026-07-14):
  10:12:00  Traffic begins increasing by 12%
  10:13:20  Deployment starts
  10:13:42  Pool-size config changes 100 -> 20 (becomes active)
  10:14:11  Connection utilization reaches 100%
  10:14:45  Payment p95 latency rises
  10:15:18  Checkout retries increase
  10:16:03  Order failures begin
  10:16:42  Packet-loss alert appears
"""

from __future__ import annotations

from typing import Dict

from app.schemas import (
    DependencyEdge,
    Evidence,
    IncidentWindow,
    ServiceNode,
    Topology,
)

DATE = "2026-07-14"


def _ts(hms: str) -> str:
    return f"{DATE}T{hms}Z"


INCIDENT_WINDOW = IncidentWindow(start=_ts("10:11:00"), end=_ts("10:18:00"))

INCIDENT_META = {
    "id": "INC-2026-0714-01",
    "title": "Checkout failures during evening peak",
    "summary": (
        "Order failures spiked between 10:14 and 10:17. Payment latency rose "
        "sharply, checkout retries increased, and a packet-loss alert fired. A "
        "configuration change to the payment database and a traffic increase "
        "both occurred in the same window."
    ),
    "severity": "SEV-1",
    "evidence_categories": [
        {"key": "metrics", "label": "Metrics", "available": True},
        {"key": "logs", "label": "Application logs", "available": True},
        {"key": "topology", "label": "Service topology", "available": True},
        {"key": "config", "label": "Configuration changes", "available": True},
        {"key": "alerts", "label": "Alerts", "available": True},
    ],
}


TOPOLOGY = Topology(
    services=[
        ServiceNode(id="gateway", label="API Gateway", tier="edge"),
        ServiceNode(id="checkout-service", label="Checkout Service", tier="app"),
        ServiceNode(id="payment-service", label="Payment Service", tier="app"),
        ServiceNode(id="order-service", label="Order Service", tier="app"),
        ServiceNode(id="payment-db", label="Payment DB", tier="data"),
        ServiceNode(id="orders-db", label="Orders DB", tier="data"),
        ServiceNode(id="network", label="Network Fabric", tier="infra"),
    ],
    # "source calls / depends on target"
    dependencies=[
        DependencyEdge(source="gateway", target="checkout-service"),
        DependencyEdge(source="checkout-service", target="payment-service"),
        DependencyEdge(source="checkout-service", target="order-service"),
        DependencyEdge(source="payment-service", target="payment-db"),
        DependencyEdge(source="order-service", target="orders-db"),
    ],
)


# --- Evidence ledger --------------------------------------------------------
# Initially admitted evidence (sealed=False) + sealed subpoena-only evidence.

EVIDENCE: Dict[str, Evidence] = {
    e.id: e
    for e in [
        # ---- Initially admitted ----
        Evidence(
            id="E-001",
            type="metric",
            source="gateway",
            timestamp=_ts("10:12:00"),
            signal="request_rate",
            value=1240,
            unit="rps",
            reliability="direct",
            raw_reference="metrics.json:112",
            description="Incoming request rate rose ~12% above the hourly mean starting 10:12.",
        ),
        Evidence(
            id="E-002",
            type="config",
            source="payment-db",
            timestamp=_ts("10:13:42"),
            signal="connection_pool_size",
            value=20,
            unit="connections",
            reliability="direct",
            raw_reference="changes.json:CFG-102",
            description="Config change CFG-102 reduced payment-db connection pool from 100 to 20 (active 10:13:42).",
        ),
        Evidence(
            id="E-003",
            type="metric",
            source="payment-db",
            timestamp=_ts("10:14:11"),
            signal="connection_pool_utilization",
            value=100,
            unit="percent",
            reliability="direct",
            raw_reference="metrics.json:481",
            description="Payment-db connection pool utilization reached 100% at 10:14:11.",
        ),
        Evidence(
            id="E-004",
            type="metric",
            source="payment-service",
            timestamp=_ts("10:14:45"),
            signal="p95_latency",
            value=4200,
            unit="ms",
            reliability="direct",
            raw_reference="metrics.json:522",
            description="Payment-service p95 latency rose from ~180ms to 4.2s at 10:14:45.",
        ),
        Evidence(
            id="E-005",
            type="log",
            source="checkout-service",
            timestamp=_ts("10:15:18"),
            signal="retry_count",
            value=863,
            unit="count/min",
            reliability="direct",
            raw_reference="logs.json:9821",
            description="Checkout-service retry rate spiked following payment timeouts at 10:15:18.",
        ),
        Evidence(
            id="E-006",
            type="metric",
            source="order-service",
            timestamp=_ts("10:16:03"),
            signal="order_failure_rate",
            value=37,
            unit="percent",
            reliability="direct",
            raw_reference="metrics.json:640",
            description="Order failure rate climbed to 37% starting 10:16:03.",
        ),
        Evidence(
            id="E-007",
            type="alert",
            source="network",
            timestamp=_ts("10:16:42"),
            signal="packet_loss",
            value=2.1,
            unit="percent",
            reliability="direct",
            raw_reference="alerts.json:AL-77",
            description="Network packet-loss alert (2.1%) fired at 10:16:42, after order failures had begun.",
        ),
        Evidence(
            id="E-008",
            type="log",
            source="payment-service",
            timestamp=_ts("10:14:30"),
            signal="connection_timeout_errors",
            value=418,
            unit="count/min",
            reliability="direct",
            raw_reference="logs.json:7710",
            description="Payment-service logged a surge of DB connection-timeout errors around 10:14:30.",
        ),
        Evidence(
            id="E-009",
            type="metric",
            source="gateway",
            timestamp=_ts("10:11:00"),
            signal="request_rate_baseline",
            value=1100,
            unit="rps",
            reliability="direct",
            raw_reference="metrics.json:090",
            description="Baseline request rate before the incident was ~1100 rps.",
        ),
        Evidence(
            id="E-010",
            type="metric",
            source="orders-db",
            timestamp=_ts("10:15:00"),
            signal="query_latency_p95",
            value=140,
            unit="ms",
            reliability="direct",
            raw_reference="metrics.json:701",
            description="Orders-db query latency stayed near baseline (~140ms) throughout the incident.",
        ),
        # ---- Sealed / subpoena-only ----
        Evidence(
            id="E-028",
            type="metric",
            source="payment-db",
            timestamp=_ts("10:14:00"),
            signal="connection_wait_time",
            value="22ms@10:11, 49ms@10:13, 1.8s@10:14, 4.2s@10:15",
            unit="series",
            reliability="direct",
            raw_reference="metrics.json:903",
            description=(
                "Payment-db connection acquisition wait time series. Wait time was flat "
                "until the pool config became active at 10:13:42, then climbed sharply."
            ),
            sealed=True,
            unlock_keywords=[
                "wait",
                "connection wait",
                "wait time",
                "db wait",
                "database wait",
                "acquisition",
            ],
        ),
        Evidence(
            id="E-030",
            type="metric",
            source="capacity-planner",
            timestamp=_ts("10:13:42"),
            signal="capacity_baseline",
            value="cap@pool100=2000rps, observed=1240rps, cap@pool20=900rps",
            unit="rps",
            reliability="direct",
            raw_reference="capacity.json:CB-14",
            description=(
                "Historical capacity baseline: at pool size 100 the system safely serves "
                "2000 rps. Observed traffic was 1240 rps (well within capacity). After the "
                "pool was cut to 20, safe capacity dropped to ~900 rps, below observed load."
            ),
            sealed=True,
            unlock_keywords=[
                "capacity",
                "baseline",
                "historical",
                "throughput capacity",
                "saturation threshold",
            ],
        ),
        Evidence(
            id="E-031",
            type="config",
            source="deploy-pipeline",
            timestamp=_ts("10:13:42"),
            signal="deployment_phase_timestamps",
            value="start=10:13:20, config_active=10:13:42, complete=10:15:30",
            unit="timestamps",
            reliability="direct",
            raw_reference="deploy.json:DP-51",
            description=(
                "Deployment phase timestamps: rollout started 10:13:20, the pool config "
                "became active at 10:13:42, and rollout completed at 10:15:30."
            ),
            sealed=True,
            unlock_keywords=[
                "deployment phase",
                "deployment timestamp",
                "activation time",
                "phase",
                "rollout",
                "deploy",
            ],
        ),
        Evidence(
            id="E-032",
            type="metric",
            source="gateway",
            timestamp=_ts("10:12:30"),
            signal="traffic_by_endpoint",
            value="/checkout=+12%, /browse=+3%, /search=+1%",
            unit="percent_change",
            reliability="direct",
            raw_reference="metrics.json:220",
            description=(
                "Traffic breakdown by endpoint. The increase was modest and broad-based, "
                "not a pathological spike on any single endpoint."
            ),
            sealed=True,
            unlock_keywords=[
                "traffic by endpoint",
                "endpoint",
                "traffic breakdown",
                "per-endpoint",
            ],
        ),
    ]
}


def initial_evidence() -> Dict[str, Evidence]:
    """Evidence admitted before the courtroom convenes (not sealed)."""
    return {eid: e for eid, e in EVIDENCE.items() if not e.sealed}


def sealed_evidence() -> Dict[str, Evidence]:
    return {eid: e for eid, e in EVIDENCE.items() if e.sealed}
