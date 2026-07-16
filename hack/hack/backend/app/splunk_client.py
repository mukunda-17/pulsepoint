"""Minimal Splunk Cloud search client (REST jobs API).

Uses a Splunk authentication token (Settings → Tokens) or a session token.
Creates a search job, polls until done, returns result rows.

Splunk Cloud management API is usually on port 8089. If that port is
unreachable from the local network, callers should fall back (see
evidence_from_splunk).
"""

from __future__ import annotations

import os
import time
from typing import Any, Dict, List, Optional
from urllib.parse import urljoin

import httpx
from dotenv import load_dotenv

load_dotenv()


class SplunkError(RuntimeError):
    pass


def _host() -> str:
    host = os.getenv("SPLUNK_HOST", "").rstrip("/")
    if not host:
        raise SplunkError(
            "SPLUNK_HOST is not set. Copy backend/.env.example to backend/.env "
            "and add your Splunk Cloud host."
        )
    return host


def _token() -> str:
    token = os.getenv("SPLUNK_TOKEN", "").strip()
    if not token:
        raise SplunkError(
            "SPLUNK_TOKEN is not set. Create a Splunk auth token and add it to backend/.env."
        )
    return token


def _verify_ssl() -> bool:
    return os.getenv("SPLUNK_VERIFY_SSL", "true").lower() not in ("0", "false", "no")


def _headers() -> Dict[str, str]:
    # Auth tokens use Bearer; some stacks also accept Splunk <token>.
    scheme = os.getenv("SPLUNK_AUTH_SCHEME", "Bearer").strip()
    return {
        "Authorization": f"{scheme} {_token()}",
    }


def _api_base() -> str:
    """Prefer management port 8089 for Splunk Cloud REST."""
    host = _host()
    # If user already included a port, keep it.
    if host.rsplit(":", 1)[-1].isdigit():
        return host
    port = os.getenv("SPLUNK_MGMT_PORT", "8089").strip()
    if port and port != "443":
        return f"{host}:{port}"
    return host


def search(
    query: str,
    earliest: str = "-15m",
    latest: str = "now",
    count: int = 200,
    poll_interval: float = 0.75,
    timeout_seconds: float = 45.0,
) -> List[Dict[str, Any]]:
    """Run an SPL search and return result rows as dicts.

    `query` may be a bare search expression (e.g. `index=app_logs ...`) or a
    full SPL starting with `search` / `|`.
    """
    base = _api_base()
    verify = _verify_ssl()
    search_query = query.strip()
    if not search_query.startswith("search") and not search_query.startswith("|"):
        search_query = f"search {search_query}"

    create_url = urljoin(base + "/", "services/search/jobs")
    form = {
        "search": search_query,
        "earliest_time": earliest,
        "latest_time": latest,
        "output_mode": "json",
        "exec_mode": "normal",
    }

    try:
        with httpx.Client(
            verify=verify,
            timeout=httpx.Timeout(10.0, connect=4.0),
            follow_redirects=False,
        ) as client:
            create = client.post(create_url, data=form, headers=_headers())
            if create.status_code in (301, 302, 303, 307, 308):
                raise SplunkError(
                    f"Splunk search redirected ({create.status_code}) from {create_url}. "
                    "Management port 8089 may be required, or use a proper auth token "
                    "(Settings → Tokens), not the HEC token."
                )
            if create.status_code >= 400:
                raise SplunkError(
                    f"Failed to create Splunk search job ({create.status_code}): "
                    f"{create.text[:400]}"
                )
            # Prefer JSON; fall back to XML sid parse
            sid: Optional[str] = None
            ctype = create.headers.get("content-type", "")
            if "json" in ctype:
                try:
                    sid = create.json().get("sid")
                except Exception:
                    sid = None
            if not sid and "<sid>" in create.text:
                sid = create.text.split("<sid>")[1].split("</sid>")[0].strip()
            if not sid:
                raise SplunkError(
                    f"Splunk did not return a job sid (status={create.status_code}): "
                    f"{create.text[:400]}"
                )

            status_url = urljoin(base + "/", f"services/search/jobs/{sid}")
            deadline = time.time() + timeout_seconds
            while True:
                if time.time() > deadline:
                    raise SplunkError(
                        f"Splunk search job {sid} timed out after {timeout_seconds}s"
                    )
                status = client.get(
                    status_url,
                    params={"output_mode": "json"},
                    headers=_headers(),
                )
                if status.status_code >= 400:
                    raise SplunkError(
                        f"Failed to poll Splunk job {sid} ({status.status_code}): "
                        f"{status.text[:300]}"
                    )
                entry = status.json().get("entry", [{}])[0]
                content = entry.get("content", {})
                if content.get("isDone") in (True, "1", 1):
                    if content.get("isFailed") in (True, "1", 1):
                        messages = content.get("messages", [])
                        raise SplunkError(f"Splunk search failed: {messages}")
                    break
                time.sleep(poll_interval)

            results_url = urljoin(base + "/", f"services/search/jobs/{sid}/results")
            results = client.get(
                results_url,
                params={"output_mode": "json", "count": count},
                headers=_headers(),
            )
            if results.status_code >= 400:
                raise SplunkError(
                    f"Failed to fetch Splunk results ({results.status_code}): "
                    f"{results.text[:300]}"
                )
            payload = results.json()
            rows: List[Dict[str, Any]] = payload.get("results", [])
            return rows
    except httpx.TransportError as exc:
        raise SplunkError(
            f"Cannot reach Splunk management API at {base} ({exc}). "
            "HEC ingest may still work on :8088; search requires :8089 or a "
            "reachable REST endpoint plus an auth token (not HEC)."
        ) from exc


def default_index() -> str:
    return os.getenv("SPLUNK_INDEX", "app_logs")


def is_configured() -> bool:
    return bool(os.getenv("SPLUNK_HOST") and os.getenv("SPLUNK_TOKEN"))
