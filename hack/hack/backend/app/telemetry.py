"""Live telemetry helpers: tail the HEC mirror log and report status."""

from __future__ import annotations

import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from dotenv import load_dotenv

load_dotenv()

_LINE_RE = re.compile(
    r"^(?P<ts>\S+)\s+(?P<level>INFO|WARN|ERROR|DEBUG|CRITICAL)\s+"
    r"(?P<service>\S+)\s+(?P<message>.+)$"
)


def log_path() -> Path:
    env = os.getenv("SPLUNK_FALLBACK_LOG", "").strip()
    if env:
        p = Path(env)
        if not p.is_absolute():
            # Resolve relative to backend cwd (typically backend/)
            p = (Path.cwd() / p).resolve()
        return p
    return (
        Path(__file__).resolve().parents[2]
        / "log_generator"
        / "logs"
        / "application.log"
    )


def parse_line(raw: str) -> Dict[str, str]:
    m = _LINE_RE.match(raw.strip())
    if not m:
        return {"raw": raw, "timestamp": "", "level": "", "service": "", "message": raw}
    d = m.groupdict()
    return {
        "raw": raw,
        "timestamp": d["ts"],
        "level": d["level"],
        "service": d["service"],
        "message": d["message"],
    }


def tail_lines(n: int = 40) -> List[Dict[str, str]]:
    path = log_path()
    if not path.is_file():
        return []
    text = path.read_text(encoding="utf-8", errors="replace")
    lines = [ln for ln in text.splitlines() if ln.strip()]
    return [parse_line(ln) for ln in lines[-max(1, n) :]]


def _parse_ts(ts: str) -> Optional[datetime]:
    if not ts:
        return None
    try:
        return datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except ValueError:
        return None


def status() -> Dict[str, Any]:
    path = log_path()
    lines = tail_lines(200)
    last = lines[-1] if lines else None
    last_ts = last["timestamp"] if last else None
    last_dt = _parse_ts(last_ts) if last_ts else None
    now = datetime.now(timezone.utc)
    fresh = bool(last_dt and (now - last_dt).total_seconds() < 15)

    skip = os.getenv("SPLUNK_SKIP_SEARCH", "").lower() in ("1", "true", "yes")
    hec = bool(os.getenv("SPLUNK_HEC_URL") and os.getenv("SPLUNK_HEC_TOKEN"))
    # HEC lives in log_generator/.env; backend may not have those vars.
    # Treat mirror file freshness + EVIDENCE_SOURCE=splunk as operational proof.
    evidence_source = os.getenv("EVIDENCE_SOURCE", "synthetic").strip().lower()

    return {
        "evidence_source": evidence_source,
        "skip_search": skip,
        "splunk_host": os.getenv("SPLUNK_HOST", ""),
        "index": os.getenv("SPLUNK_INDEX", "app_logs"),
        "log_path": str(path),
        "log_exists": path.is_file(),
        "last_log_time": last_ts,
        "recent_count": len(lines),
        "hec_configured": hec
        or evidence_source == "splunk",  # generator ships HEC separately
        "generator_fresh": fresh,
        "pull_mode": "hec_mirror" if skip or evidence_source == "splunk" else "splunk_search",
    }
