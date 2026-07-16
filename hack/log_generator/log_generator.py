"""Continuously generate realistic application logs and ship them to Splunk HEC.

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

# (level, weight, message templates)
MESSAGES = [
    ("INFO", 50, [
        "Request received",
        "Request completed successfully",
        "Health check passed",
        "Cache hit",
        "Session validated",
        "Processing payment",
        "Inventory lookup completed",
        "Auth token refreshed",
    ]),
    ("WARN", 25, [
        "Retrying request",
        "Slow response detected",
        "Connection pool near capacity",
        "Rate limit approaching",
        "Stale cache entry used",
        "Upstream latency elevated",
    ]),
    ("ERROR", 25, [
        "Connection timeout",
        "Too many connections",
        "Payment declined by processor",
        "Database query failed",
        "Authentication failed",
        "Upstream service unavailable",
        "Request aborted after retries",
    ]),
]

INTERVAL_SECONDS = 2
LOG_PATH = Path(__file__).resolve().parent / "logs" / "application.log"
SOURCETYPE = "app:application"


def _weighted_level_and_message() -> tuple[str, str]:
    levels = [m[0] for m in MESSAGES]
    weights = [m[1] for m in MESSAGES]
    idx = random.choices(range(len(MESSAGES)), weights=weights, k=1)[0]
    level, _, templates = MESSAGES[idx]
    return level, random.choice(templates)


def _format_line(ts: str, level: str, service: str, message: str) -> str:
    return f"{ts} {level} {service} {message}"


def _hec_configured() -> bool:
    return bool(os.getenv("SPLUNK_HEC_URL") and os.getenv("SPLUNK_HEC_TOKEN"))


def _send_hec(client: httpx.Client, ts: str, level: str, service: str, message: str) -> None:
    url = os.getenv("SPLUNK_HEC_URL", "").rstrip("/")
    token = os.getenv("SPLUNK_HEC_TOKEN", "")
    index = os.getenv("SPLUNK_INDEX", "app_logs")
    verify = os.getenv("SPLUNK_VERIFY_SSL", "true").lower() not in ("0", "false", "no")

    # Epoch seconds for HEC time field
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
        },
    }
    headers = {
        "Authorization": f"Splunk {token}",
        "Content-Type": "application/json",
    }
    # Allow URL to be either base (...:8088) or full collector path
    if url.endswith("/services/collector") or url.endswith("/services/collector/event"):
        endpoint = url
    else:
        endpoint = f"{url}/services/collector"

    resp = client.post(endpoint, json=payload, headers=headers, verify=verify, timeout=15.0)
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
        print(f"HEC enabled → index={os.getenv('SPLUNK_INDEX', 'app_logs')}")

    print(f"Appending logs to {LOG_PATH} every {INTERVAL_SECONDS}s. Ctrl+C to stop.")

    with httpx.Client() as client:
        while True:
            ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            level, message = _weighted_level_and_message()
            service = random.choice(SERVICES)
            line = _format_line(ts, level, service, message)

            with LOG_PATH.open("a", encoding="utf-8") as f:
                f.write(line + "\n")
            print(line)

            if hec_ok:
                try:
                    _send_hec(client, ts, level, service, message)
                except Exception as exc:  # keep generating even if Splunk is down
                    print(f"HEC send failed: {exc}", file=sys.stderr)

            time.sleep(INTERVAL_SECONDS)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nStopped.")
