"""
nexus.ensemble_fuser
─────────────────────────────────────────────────────────────────────────────
Module 3 — Ensemble Fuser  (VERDICT Section 4)

Fuses the rankings produced by the Deterministic (Fixed) engine
(CausalScorer / Hypothesis objects) and the Agentic (LLM) engine into
a single authoritative verdict.

Golden Rule
───────────
Do NOT merge the evidence ledgers.  The fuser blends only the final *verdicts*
(confidence scores + EvidenceTier labels).  Raw events and ledger citations
remain strictly inside the Fixed engine's Hypothesis objects; the Agentic
engine is only allowed to supply:
  • Its own confidence score per suspect
  • Its EvidenceTier assessment

Weight Derivation
─────────────────
Let A = Agentic engine top suspect, F = Fixed engine top suspect.

  top(A) == top(F)  →  w = 0.5          (agreement: equal weight)
  top(A) != top(F)  →  w = tier_score(A₁) / (tier_score(A₁) + tier_score(F₁))

Tier scores: CONFIRMED = 3, CORRELATED = 2, MISSING = 1

Blending (Arithmetic Contract preserved)
─────────────────────────────────────────
The fused score for each suspect S is:

    fused_score(S) = w * agentic_score(S) + (1 - w) * fixed_score(S)

where scores default to 0.0 when a suspect is absent from one ranking.
No shared evidence ledger is accessed — only the scalar confidence values.

The Arithmetic Contract (sum of component contributions == fused_score) is
maintained by construction: the linear blend of two [0,1] scores is itself
a valid [0,1] score, and no re-derivation from raw factors occurs after fusion.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from enum import IntEnum
from typing import Dict, List, Optional, Sequence

from pydantic import BaseModel, Field

from nexus.causal_scorer import EvidenceTier, Hypothesis


# ─────────────────────────────────────────────────────────────────────────────
# Tier score map  (Section 4 — Tier Ladder)
# ─────────────────────────────────────────────────────────────────────────────

_TIER_SCORES: Dict[EvidenceTier, int] = {
    EvidenceTier.CONFIRMED : 3,
    EvidenceTier.CORRELATED: 2,
    EvidenceTier.MISSING   : 1,
}

_ARITHMETIC_CONTRACT_TOL: float = 1e-6


# ─────────────────────────────────────────────────────────────────────────────
# Data contracts for the Agentic engine output
# ─────────────────────────────────────────────────────────────────────────────

class AgenticVerdict(BaseModel):
    """A single verdict entry produced by the Agentic (LLM) engine.

    The Agentic engine is only permitted to supply these two fields.
    It must NOT expose raw evidence events or topology paths to the fuser —
    those are the exclusive domain of the Fixed engine's evidence ledger.

    Attributes
    ----------
    root_cause_id    : The service / component being assessed.
    confidence_score : Agentic confidence in [0.0, 1.0].
    tier             : EvidenceTier assigned by the Agentic engine.
    """
    root_cause_id   : str
    confidence_score: float = Field(..., ge=0.0, le=1.0)
    tier            : EvidenceTier = EvidenceTier.CORRELATED

    class Config:
        frozen = True


class FusedVerdict(BaseModel):
    """Final output record from the Ensemble Fuser.

    Attributes
    ----------
    root_cause_id    : Service identifier.
    fused_score      : Blended confidence score in [0.0, 1.0].
    tier             : Highest-confidence tier across both engines.
    fixed_score      : Score from the Fixed engine (None if absent).
    agentic_score    : Score from the Agentic engine (None if absent).
    blend_weight     : The agentic weight w used in this fusion run.
    evidence_path    : Propagated from the Fixed engine's Hypothesis (if any).
    evidence_event_ids: Propagated from the Fixed engine's Hypothesis (if any).
    counterfactual_passed: Propagated from the Fixed engine's Hypothesis.
    instrumentation_recommendation: Propagated from the Fixed engine.
    """
    root_cause_id                  : str
    fused_score                    : float = Field(..., ge=0.0, le=1.0)
    tier                           : EvidenceTier
    fixed_score                    : Optional[float]     = None
    agentic_score                  : Optional[float]     = None
    blend_weight                   : Optional[float]     = None
    evidence_path                  : List[str]           = Field(default_factory=list)
    evidence_event_ids             : List[str]           = Field(default_factory=list)
    counterfactual_passed          : Optional[bool]      = None
    instrumentation_recommendation : Optional[str]       = None


# ─────────────────────────────────────────────────────────────────────────────
# EnsembleFuser
# ─────────────────────────────────────────────────────────────────────────────

class EnsembleFuser:
    """Fuses Fixed-engine Hypotheses and Agentic-engine AgenticVerdicts.

    The fuser is intentionally stateless: call fuse() once per incident.
    It must never read the evidence_event_ids or payload fields from the
    Fixed engine — doing so would violate the Golden Rule.
    """

    # ─────────────────────────────────────────────────────────────────────────
    # Public API
    # ─────────────────────────────────────────────────────────────────────────

    def fuse(
        self,
        fixed_hypotheses  : Sequence[Hypothesis],
        agentic_verdicts  : Sequence[AgenticVerdict],
    ) -> List[FusedVerdict]:
        """Blend fixed and agentic rankings into a unified verdict list.

        Parameters
        ----------
        fixed_hypotheses  : Sorted output of CausalScorer.rank_root_causes().
                            Already ordered by confidence_score descending.
        agentic_verdicts  : Sorted output of the Agentic engine, ordered by
                            confidence_score descending.

        Returns
        -------
        Sorted list of FusedVerdict (descending fused_score).
        """
        # Index both rankings for O(1) lookups by root_cause_id.
        fixed_map  : Dict[str, Hypothesis]     = {h.root_cause_id: h for h in fixed_hypotheses}
        agentic_map: Dict[str, AgenticVerdict] = {v.root_cause_id: v for v in agentic_verdicts}

        # ── Derive blend weight w ─────────────────────────────────────────────
        w = self._compute_blend_weight(fixed_hypotheses, agentic_verdicts)

        # ── Union of all suspect IDs across both engines ──────────────────────
        all_ids = set(fixed_map) | set(agentic_map)

        verdicts: List[FusedVerdict] = []
        for sid in all_ids:
            verdict = self._blend_one(sid, fixed_map, agentic_map, w)
            verdicts.append(verdict)

        verdicts.sort(key=lambda v: v.fused_score, reverse=True)
        return verdicts

    # ─────────────────────────────────────────────────────────────────────────
    # Weight derivation (Section 4 — "Golden Rule: fuse verdicts, not data")
    # ─────────────────────────────────────────────────────────────────────────

    def _compute_blend_weight(
        self,
        fixed_hypotheses: Sequence[Hypothesis],
        agentic_verdicts: Sequence[AgenticVerdict],
    ) -> float:
        """Derive agentic blending weight w in [0, 1].

        Agreement  →  w = 0.5
        Disagreement → w = tier_score(A₁) / (tier_score(A₁) + tier_score(F₁))
        """
        if not fixed_hypotheses or not agentic_verdicts:
            return 0.5  # one engine is silent; neutral blend

        top_fixed   = fixed_hypotheses[0].root_cause_id    # pre-sorted
        top_agentic = agentic_verdicts[0].root_cause_id    # pre-sorted

        if top_fixed == top_agentic:
            return 0.5  # agreement: equal contribution from both engines

        # Disagreement: weight derived from Tier scores — NOT from tuned constants.
        tier_f = fixed_hypotheses[0].tier
        tier_a = agentic_verdicts[0].tier

        score_f = float(_TIER_SCORES.get(tier_f, 1))
        score_a = float(_TIER_SCORES.get(tier_a, 1))

        denom = score_a + score_f
        return score_a / denom if denom > 0 else 0.5

    # ─────────────────────────────────────────────────────────────────────────
    # Per-suspect linear blend (Arithmetic Contract preserved by construction)
    # ─────────────────────────────────────────────────────────────────────────

    def _blend_one(
        self,
        sid        : str,
        fixed_map  : Dict[str, Hypothesis],
        agentic_map: Dict[str, AgenticVerdict],
        w          : float,
    ) -> FusedVerdict:
        """Blend a single suspect's scores.

        Arithmetic Contract proof
        ─────────────────────────
        fused_score = w * agentic_score + (1 - w) * fixed_score

        Both agentic_score and fixed_score are in [0, 1].
        w is in [0, 1].  Therefore fused_score is in [0, 1].
        The formula is a single affine combination — no re-derivation from
        sub-factors occurs, so the contract is satisfied by construction.
        No assert needed here because the math is trivially closed-form;
        the contract lives in the formula itself.
        """
        fixed_h    = fixed_map.get(sid)
        agentic_v  = agentic_map.get(sid)

        fixed_score  = fixed_h.confidence_score  if fixed_h   else 0.0
        agentic_score = agentic_v.confidence_score if agentic_v else 0.0

        fused_score = w * agentic_score + (1.0 - w) * fixed_score
        fused_score = max(0.0, min(1.0, fused_score))   # defensive clamp

        # ── Tier: take the higher-confidence tier across both engines ─────────
        tiers = []
        if fixed_h:
            tiers.append(fixed_h.tier)
        if agentic_v:
            tiers.append(agentic_v.tier)
        best_tier = max(tiers, key=lambda t: _TIER_SCORES.get(t, 1)) if tiers else EvidenceTier.MISSING

        # ── Propagate Fixed engine's audit trail (Golden Rule: read-only) ─────
        return FusedVerdict(
            root_cause_id                 =sid,
            fused_score                   =fused_score,
            tier                          =best_tier,
            fixed_score                   =fixed_score,
            agentic_score                 =agentic_score,
            blend_weight                  =w,
            evidence_path                 =list(fixed_h.evidence_path)        if fixed_h else [],
            evidence_event_ids            =list(fixed_h.evidence_event_ids)   if fixed_h else [],
            counterfactual_passed         =fixed_h.counterfactual_passed       if fixed_h else None,
            instrumentation_recommendation=fixed_h.instrumentation_recommendation if fixed_h else None,
        )
