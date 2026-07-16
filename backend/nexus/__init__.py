"""
nexus package — VERDICT Neuro-Symbolic RCA engine.

Exports the primary public API:
  CausalScorer   — Stage 3 deterministic ranker
  EnsembleFuser  — Stage 4 fixed × agentic fusion
  Event          — canonical event envelope
  Hypothesis     — ranked root-cause hypothesis
  EvidenceTier   — CONFIRMED / CORRELATED / MISSING
"""

from nexus.causal_scorer import (
    CausalScorer,
    Event,
    EventSource,
    EvidenceTier,
    Hypothesis,
)
from nexus.ensemble_fuser import EnsembleFuser, AgenticVerdict, FusedVerdict

__all__ = [
    "CausalScorer",
    "Event",
    "EventSource",
    "EvidenceTier",
    "Hypothesis",
    "EnsembleFuser",
    "AgenticVerdict",
    "FusedVerdict",
]
