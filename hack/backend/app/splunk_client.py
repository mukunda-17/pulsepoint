"""Minimal Splunk Cloud search client (REST jobs API).

Uses a Splunk authentication token (Settings → Tokens) or a session token.
Creates a oneshot-style search job, polls until done, returns result rows.
"""

from __future__ import annotations

import os
import time
from typing import Any, Dict, List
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
    return {
        "Authorization": f"Bearer {_token()}",
    }


def search(
    query: str,
    earliest: str = "-15m",
    latest: str = "now",
    count: int = 200,
    poll_interval: float = 0.75,
    timeout_seconds: float = 60.0,
) -> List[Dict[str, Any]]:
    """Run an SPL search and return result rows as dicts.

    `query` may be a bare search expression (e.g. `index=app_logs ...`) or a
    full SPL starting with `search` / `|`.
    """
    host = _host()
    verify = _verify_ssl()
    search_query = query.strip()
    if not search_query.startswith("search") and not search_query.startswith("|"):
        search_query = f"search {search_query}"

    create_url = urljoin(host + "/", "services/search/jobs")
    form = {
        "search": search_query,
        "earliest_time": earliest,
        "latest_time": latest,
        "output_mode": "json",
        "exec_mode": "normal",
    }

    with httpx.Client(verify=verify, timeout=30.0) as client:
        create = client.post(create_url, data=form, headers=_headers())
        if create.status_code >= 400:
            raise SplunkError(
                f"Failed to create Splunk search job ({create.status_code}): {create.text}"
            )
        sid = create.json().get("sid")
        if not sid:
            # Some deployments return XML; try form-style parse fallback
            text = create.text
            if "<sid>" in text:
                sid = text.split("<sid>")[1].split("</sid>")[0].strip()
            else:
                raise SplunkError(f"Splunk did not return a job sid: {create.text[:500]}")

        status_url = urljoin(host + "/", f"services/search/jobs/{sid}")
        deadline = time.time() + timeout_seconds
        while True:
            if time.time() > deadline:
                raise SplunkError(f"Splunk search job {sid} timed out after {timeout_seconds}s")
            status = client.get(
                status_url,
                params={"output_mode": "json"},
                headers=_headers(),
            )
            if status.status_code >= 400:
                raise SplunkError(
                    f"Failed to poll Splunk job {sid} ({status.status_code}): {status.text}"
                )
            entry = status.json().get("entry", [{}])[0]
            content = entry.get("content", {})
            if content.get("isDone") in (True, "1", 1):
                if content.get("isFailed") in (True, "1", 1):
                    messages = content.get("messages", [])
                    raise SplunkError(f"Splunk search failed: {messages}")
                break
            time.sleep(poll_interval)

        results_url = urljoin(host + "/", f"services/search/jobs/{sid}/results")
        results = client.get(
            results_url,
            params={"output_mode": "json", "count": count},
            headers=_headers(),
        )
        if results.status_code >= 400:
            raise SplunkError(
                f"Failed to fetch Splunk results ({results.status_code}): {results.text}"
            )
        payload = results.json()
        rows: List[Dict[str, Any]] = payload.get("results", [])
        return rows


def default_index() -> str:
    return os.getenv("SPLUNK_INDEX", "app_logs")


def is_configured() -> bool:
    return bool(os.getenv("SPLUNK_HOST") and os.getenv("SPLUNK_TOKEN"))
