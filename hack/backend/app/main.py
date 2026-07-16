"""FastAPI entrypoint for the Incident Courtroom backend.

Endpoints:
  GET /api/health  -> basic health + model name + evidence source
  GET /api/case    -> incident metadata, topology, evidence categories
  GET /api/run     -> Server-Sent Events stream of the full courtroom run
"""

from __future__ import annotations

import json

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sse_starlette.sse import EventSourceResponse

from app.llm import model_name
from app.orchestrator import evidence_source, get_case_preview, run_courtroom

app = FastAPI(title="Incident Courtroom", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "model": model_name(),
        "evidence_source": evidence_source(),
    }


@app.get("/api/case")
def case():
    return get_case_preview()


@app.get("/api/run")
async def run():
    async def event_generator():
        try:
            async for event in run_courtroom():
                yield {
                    "event": event["event"],
                    "data": json.dumps(event["data"], default=str),
                }
        except Exception as exc:  # surface failures to the UI, no silent fallback
            yield {
                "event": "error",
                "data": json.dumps({"message": str(exc), "type": type(exc).__name__}),
            }

    return EventSourceResponse(event_generator())
