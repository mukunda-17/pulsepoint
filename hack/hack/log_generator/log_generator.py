"""Continuously generate scripted incident logs and ship them to Splunk HEC.

Repeating scenario cycle (~2–3 min):
  normal -> auth WARN ramp -> auth/db ERROR storm -> downstream cascade -> cool-down

Writes one line every 2 seconds to logs/application.log and, when configured,
POSTs the same event to Splunk Cloud via HTTP Event Collector.
"""

from __future__ import annotations

import os
import random
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx
from dotenv import load_dotenv

load_dotenv()

SERVICES = [
    "gateway",
    "payment-service",
    "payment-db",
    "auth-service",
    "inventory-service",
]

INTERVAL_SECONDS = 2
LOG_PATH = Path(__file__).resolve().parent / "logs" / "application.log"
SOURCETYPE = "app:application"

# (phase_name, ticks, emitter) — emitters return (level, service, message)
PHASES: list[tuple[str, int]] = [
    ("normal", 12),
    ("auth_warn", 10),
    ("error_storm", 14),
    ("cascade", 12),
    ("cooldown", 10),
]


def _incident_id() -> str:
    return datetime.now(timezone.utc).strftime("INC-%Y%m%d-%H")


def _emit_normal() -> tuple[str, str, str]:
    msgs = [
        ("INFO", "gateway", "Request received"),
        ("INFO", "gateway", "Request completed successfully"),
        ("INFO", "auth-service", "Session validated"),
        ("INFO", "auth-service", "Auth token refreshed"),
        ("INFO", "payment-service", "Processing payment"),
        ("INFO", "inventory-service", "Inventory lookup completed"),
        ("INFO", "payment-db", "Health check passed"),
        ("INFO", "gateway", "Cache hit"),
    ]
    return random.choice(msgs)


def _emit_auth_warn() -> tuple[str, str, str]:
    msgs = [
        ("WARN", "auth-service", "Retrying request"),
        ("WARN", "auth-service", "Upstream latency elevated"),
        ("WARN", "auth-service", "Rate limit approaching"),
        ("WARN", "auth-service", "Connection pool near capacity"),
        ("INFO", "gateway", "Request received"),
        ("WARN", "payment-service", "Slow response detected"),
    ]
    return random.choice(msgs)


def _emit_error_storm() -> tuple[str, str, str]:
    msgs = [
        ("ERROR", "auth-service", "Connection timeout"),
        ("ERROR", "auth-service", "Authentication failed"),
        ("ERROR", "payment-db", "Too many connections"),
        ("ERROR", "payment-db", "Database query failed"),
        ("ERROR", "payment-db", "Connection timeout"),
        ("WARN", "auth-service", "Retrying request"),
        ("WARN", "payment-db", "Connection pool near capacity"),
    ]
    return random.choice(msgs)


def _emit_cascade() -> tuple[str, str, str]:
    msgs = [
        ("ERROR", "payment-service", "Upstream service unavailable"),
        ("ERROR", "payment-service", "Payment declined by processor"),
        ("ERROR", "gateway", "Request aborted after retries"),
        ("ERROR", "gateway", "Connection timeout"),
        ("ERROR", "inventory-service", "Upstream service unavailable"),
        ("WARN", "gateway", "Retrying request"),
        ("WARN", "payment-service", "Upstream latency elevated"),
    ]
    return random.choice(msgs)


def _emit_cooldown() -> tuple[str, str, str]:
    msgs = [
        ("INFO", "gateway", "Request completed successfully"),
        ("INFO", "auth-service", "Session validated"),
        ("WARN", "payment-db", "Stale cache entry used"),
        ("INFO", "payment-service", "Processing payment"),
        ("INFO", "inventory-service", "Health check passed"),
    ]
    return random.choice(msgs)


_EMITTERS = {
    "normal": _emit_normal,
    "auth_warn": _emit_auth_warn,
    "error_storm": _emit_error_storm,
    "cascade": _emit_cascade,
    "cooldown": _emit_cooldown,
}


def _format_line(ts: str, level: str, service: str, message: str) -> str:
    return f"{ts} {level} {service} {message}"


def _hec_configured() -> bool:
    return bool(os.getenv("SPLUNK_HEC_URL") and os.getenv("SPLUNK_HEC_TOKEN"))


def _send_hec(
    client: httpx.Client,
    ts: str,
    level: str,
    service: str,
    message: str,
    *,
    incident_id: str,
    scenario: str,
) -> None:
    url = os.getenv("SPLUNK_HEC_URL", "").rstrip("/")
    token = os.getenv("SPLUNK_HEC_TOKEN", "")
    index = os.getenv("SPLUNK_INDEX", "app_logs")

    try:
        epoch = datetime.fromisoformat(ts.replace("Z", "+00:00")).timestamp()
    except ValueError:
        epoch = time.time()

    payload = {
        "time": epoch,
        "sourcetype": SOURCETYPE,
        "source": service,
        "index": index,
        "event": {
            "message": message,
            "level": level,
            "service": service,
            "raw": _format_line(ts, level, service, message),
            "incident_id": incident_id,
            "scenario": scenario,
        },
    }
    headers = {
        "Authorization": f"Splunk {token}",
        "Content-Type": "application/json",
    }
    if url.endswith("/services/collector") or url.endswith("/services/collector/event"):
        endpoint = url
    else:
        endpoint = f"{url}/services/collector"

    resp = client.post(endpoint, json=payload, headers=headers, timeout=15.0)
    resp.raise_for_status()


def main() -> None:
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)

    hec_ok = _hec_configured()
    if not hec_ok:
        print(
            "WARNING: SPLUNK_HEC_URL / SPLUNK_HEC_TOKEN not set. "
            "Writing local logs only. Copy .env.example to .env to enable HEC.",
            file=sys.stderr,
        )
    else:
        print(f"HEC enabled -> index={os.getenv('SPLUNK_INDEX', 'app_logs')}")

    print(
        f"Scripted incident cycles -> {LOG_PATH} every {INTERVAL_SECONDS}s. Ctrl+C to stop."
    )

    verify = os.getenv("SPLUNK_VERIFY_SSL", "true").lower() not in ("0", "false", "no")
    phase_idx = 0
    tick = 0
    incident_id = _incident_id()

    with httpx.Client(verify=verify) as client:
        while True:
            phase_name, phase_len = PHASES[phase_idx]
            if tick == 0:
                print(f"-- scenario={phase_name} incident={incident_id} --")

            level, service, message = _EMITTERS[phase_name]()
            ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            line = _format_line(ts, level, service, message)

            with LOG_PATH.open("a", encoding="utf-8") as f:
                f.write(line + "\n")
            print(line)

            if hec_ok:
                try:
                    _send_hec(
                        client,
                        ts,
                        level,
                        service,
                        message,
                        incident_id=incident_id,
                        scenario=phase_name,
                    )
                except Exception as exc:
                    print(f"HEC send failed: {exc}", file=sys.stderr)

            tick += 1
            if tick >= phase_len:
                tick = 0
                phase_idx = (phase_idx + 1) % len(PHASES)
                if phase_idx == 0:
                    incident_id = _incident_id()

            time.sleep(INTERVAL_SECONDS)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nStopped.")
