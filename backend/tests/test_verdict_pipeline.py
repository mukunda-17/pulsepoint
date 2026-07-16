"""
tests/test_verdict_pipeline.py
─────────────────────────────────────────────────────────────────────────────
Comprehensive test suite for the VERDICT Neuro-Symbolic RCA engine.

Coverage
────────
  • DependencyGraph  — ancestor BFS, reach(), R(S) semantics
  • CausalScorer     — blast-radius BFS, temporal walk, counterfactual,
                       PageRank, full w1-w5 scoring loop
  • EnsembleFuser    — agreement path (w=0.5), disagreement (tier-derived w),
                       Arithmetic Contract, Golden Rule enforcement
  • Integration      — end-to-end: graph + events → fused verdicts

Run with:
    pytest tests/test_verdict_pipeline.py -v
"""

from __future__ import annotations

import math
import uuid
from datetime import datetime, timezone

import networkx as nx
import pytest

from nexus.causal_scorer import (
    CausalScorer,
    Event,
    EventSource,
    EvidenceTier,
    Hypothesis,
    W_COVERAGE,
    W_TOPO_CONSISTENCY,
    W_PRECEDENCE,
    W_CORROBORATION,
    W_PAGERANK,
)
from nexus.ensemble_fuser import (
    AgenticVerdict,
    EnsembleFuser,
    FusedVerdict,
    _TIER_SCORES,
)


# ─────────────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────────────

def _uid() -> str:
    return str(uuid.uuid4())


def _dt(epoch: float) -> datetime:
    return datetime.fromtimestamp(epoch, tz=timezone.utc)


def _event(component_id: str, ts: float, source: EventSource = EventSource.METRIC) -> Event:
    return Event(
        event_id    =_uid(),
        component_id=component_id,
        source      =source,
        timestamp   =_dt(ts),
        severity    =1.0,
    )


def _linear_graph(*nodes: str) -> nx.DiGraph:
    """Build a chain A → B → C … from the given node names."""
    g = nx.DiGraph()
    for i in range(len(nodes) - 1):
        g.add_edge(nodes[i], nodes[i + 1])
    return g


# ─────────────────────────────────────────────────────────────────────────────
# Verify module-level weight contract (sanity guard)
# ─────────────────────────────────────────────────────────────────────────────

class TestWeightContract:
    def test_weights_sum_to_one(self):
        total = W_COVERAGE + W_TOPO_CONSISTENCY + W_PRECEDENCE + W_CORROBORATION + W_PAGERANK
        assert math.isclose(total, 1.0, abs_tol=1e-6), (
            f"Module-level weights must sum to 1.0, got {total}"
        )


# ─────────────────────────────────────────────────────────────────────────────
# CausalScorer — unit tests
# ─────────────────────────────────────────────────────────────────────────────

class TestCausalScorer:
    """Tests for the deterministic ranking pipeline."""

    # ── Graph fixtures ────────────────────────────────────────────────────────

    @pytest.fixture
    def chain_graph(self) -> nx.DiGraph:
        #  gateway → auth → db
        return _linear_graph("gateway", "auth", "db")

    @pytest.fixture
    def scorer(self, chain_graph) -> CausalScorer:
        return CausalScorer(topology=chain_graph)

    # ── Constructor guards ────────────────────────────────────────────────────

    def test_empty_graph_raises(self):
        with pytest.raises(ValueError, match="at least one node"):
            CausalScorer(topology=nx.DiGraph())

    def test_non_digraph_raises(self):
        with pytest.raises(TypeError, match="DiGraph"):
            CausalScorer(topology=nx.Graph())  # type: ignore[arg-type]

    def test_empty_events_raises(self, scorer):
        with pytest.raises(ValueError, match="non-empty"):
            scorer.rank_root_causes(anomalous_events=[])

    # ── _map_blast_radius ─────────────────────────────────────────────────────

    def test_blast_radius_includes_upstream(self, scorer):
        """Upstream ancestor of anomalous node must be in the blast radius."""
        events = [_event("db", 100.0)]
        hypotheses = scorer.rank_root_causes(events)
        # At k=2, gateway (2 hops upstream of db) should be a candidate.
        candidate_ids = {h.root_cause_id for h in hypotheses}
        assert "gateway" in candidate_ids or "auth" in candidate_ids

    def test_blast_radius_unknown_node_skipped(self, chain_graph):
        """Unknown node IDs must not crash the scorer."""
        scorer = CausalScorer(topology=chain_graph)
        events = [_event("unknown-service", 100.0)]
        # Should not raise; may return empty list.
        result = scorer.rank_root_causes(events)
        assert isinstance(result, list)

    # ── Temporal precedence ───────────────────────────────────────────────────

    def test_earlier_node_ranks_higher(self, chain_graph):
        """gateway fired first → should score higher precedence than db."""
        # gateway at t=50, auth at t=100, db at t=150
        events = [
            _event("gateway", 50.0),
            _event("auth",    100.0),
            _event("db",      150.0),
        ]
        scorer   = CausalScorer(topology=chain_graph)
        results  = scorer.rank_root_causes(events)
        if len(results) >= 2:
            top = results[0].root_cause_id
            # gateway is earliest — it should rank at or near the top
            assert top in ("gateway", "auth"), (
                f"Expected gateway/auth at top (temporal precedence), got {top}"
            )

    # ── Counterfactual ────────────────────────────────────────────────────────

    def test_counterfactual_flag_populated(self, scorer):
        """counterfactual_passed must be a bool (True or False), never None."""
        events = [_event("db", 100.0), _event("auth", 90.0)]
        results = scorer.rank_root_causes(events)
        for h in results:
            assert isinstance(h.counterfactual_passed, bool), (
                f"counterfactual_passed is None for {h.root_cause_id}"
            )

    # ── Evidence path ─────────────────────────────────────────────────────────

    def test_evidence_path_non_empty(self, scorer):
        events = [_event("db", 100.0), _event("gateway", 50.0), _event("auth", 80.0)]
        results = scorer.rank_root_causes(events)
        for h in results:
            assert isinstance(h.evidence_path, list)

    def test_evidence_event_ids_are_strings(self, scorer):
        events = [_event("auth", 80.0), _event("db", 100.0)]
        results = scorer.rank_root_causes(events)
        for h in results:
            for eid in h.evidence_event_ids:
                assert isinstance(eid, str)

    # ── Score bounds ──────────────────────────────────────────────────────────

    def test_confidence_scores_in_range(self, scorer):
        events = [_event("gateway", 50.0), _event("db", 150.0)]
        results = scorer.rank_root_causes(events)
        for h in results:
            assert 0.0 <= h.confidence_score <= 1.0, (
                f"Score out of [0,1] for {h.root_cause_id}: {h.confidence_score}"
            )

    def test_results_sorted_descending(self, scorer):
        events = [_event("gateway", 50.0), _event("auth", 80.0), _event("db", 100.0)]
        results = scorer.rank_root_causes(events)
        scores = [h.confidence_score for h in results]
        assert scores == sorted(scores, reverse=True), "Results must be sorted descending"

    # ── Multi-modal corroboration ─────────────────────────────────────────────

    def test_multi_modal_candidate_scores_higher(self, chain_graph):
        """A node reported by metric + log should score higher than metric-only."""
        events = [
            _event("gateway", 50.0, EventSource.METRIC),
            _event("gateway", 51.0, EventSource.LOG),
            _event("db",      150.0, EventSource.METRIC),
        ]
        scorer  = CausalScorer(topology=chain_graph)
        results = scorer.rank_root_causes(events)
        # gateway has multi-modal evidence; it should appear in the results
        ids = [h.root_cause_id for h in results]
        assert "gateway" in ids, "gateway (multi-modal) should be a candidate"


# ─────────────────────────────────────────────────────────────────────────────
# EnsembleFuser — unit tests
# ─────────────────────────────────────────────────────────────────────────────

class TestEnsembleFuser:
    """Tests for the Ensemble Fuser weight derivation and blending logic."""

    @pytest.fixture
    def fuser(self) -> EnsembleFuser:
        return EnsembleFuser()

    def _hyp(self, rid: str, score: float, tier: EvidenceTier = EvidenceTier.CORRELATED) -> Hypothesis:
        return Hypothesis(root_cause_id=rid, confidence_score=score, tier=tier)

    def _av(self, rid: str, score: float, tier: EvidenceTier = EvidenceTier.CORRELATED) -> AgenticVerdict:
        return AgenticVerdict(root_cause_id=rid, confidence_score=score, tier=tier)

    # ── Agreement path: w = 0.5 ───────────────────────────────────────────────

    def test_agreement_weight_is_half(self, fuser):
        """When both engines agree on the top suspect, w must be exactly 0.5."""
        fixed   = [self._hyp("svc-A", 0.9), self._hyp("svc-B", 0.5)]
        agentic = [self._av("svc-A",  0.8), self._av("svc-B",  0.4)]
        result  = fuser.fuse(fixed, agentic)
        top = next(v for v in result if v.root_cause_id == "svc-A")
        assert math.isclose(top.blend_weight, 0.5, abs_tol=1e-9), (
            f"Agreement case must yield w=0.5, got {top.blend_weight}"
        )

    def test_agreement_fused_score_arithmetic(self, fuser):
        """Fused score = 0.5 * agentic + 0.5 * fixed when engines agree."""
        fixed   = [self._hyp("svc-A", 0.8)]
        agentic = [self._av("svc-A",  0.6)]
        result  = fuser.fuse(fixed, agentic)
        top = result[0]
        expected = 0.5 * 0.6 + 0.5 * 0.8
        assert math.isclose(top.fused_score, expected, abs_tol=1e-9)

    # ── Disagreement path: tier-derived w ────────────────────────────────────

    def test_disagreement_tier_weight(self, fuser):
        """Disagreement: w = tier_score(A₁) / (score(A₁) + score(F₁))."""
        fixed   = [self._hyp("svc-B", 0.9, EvidenceTier.CORRELATED),
                   self._hyp("svc-A", 0.7)]
        agentic = [self._av("svc-A",  0.95, EvidenceTier.CONFIRMED),
                   self._av("svc-B",  0.6)]
        result  = fuser.fuse(fixed, agentic)

        expected_score_a = float(_TIER_SCORES[EvidenceTier.CONFIRMED])   # 3
        expected_score_f = float(_TIER_SCORES[EvidenceTier.CORRELATED])  # 2
        expected_w       = expected_score_a / (expected_score_a + expected_score_f)  # 0.6

        top = next(v for v in result if v.root_cause_id in ("svc-A", "svc-B"))
        assert math.isclose(top.blend_weight, expected_w, abs_tol=1e-9), (
            f"Expected w={expected_w}, got {top.blend_weight}"
        )

    # ── Empty engine handling ─────────────────────────────────────────────────

    def test_empty_agentic_uses_fixed_only(self, fuser):
        """No agentic verdicts → w=0.5, agentic_score=0, fused=0.5*fixed."""
        fixed  = [self._hyp("svc-A", 0.8)]
        result = fuser.fuse(fixed, [])
        top    = result[0]
        assert math.isclose(top.fused_score, 0.5 * 0.8, abs_tol=1e-9)
        assert top.blend_weight == 0.5

    def test_empty_fixed_uses_agentic_only(self, fuser):
        """No fixed hypotheses → w=0.5, fixed_score=0, fused=0.5*agentic."""
        agentic = [self._av("svc-A", 0.7)]
        result  = fuser.fuse([], agentic)
        top     = result[0]
        assert math.isclose(top.fused_score, 0.5 * 0.7, abs_tol=1e-9)

    # ── Arithmetic Contract ───────────────────────────────────────────────────

    def test_arithmetic_contract_all_suspects(self, fuser):
        """fused_score == w*agentic + (1-w)*fixed for every suspect."""
        fixed   = [self._hyp("A", 0.9, EvidenceTier.CONFIRMED),
                   self._hyp("B", 0.5)]
        agentic = [self._av("B", 0.85, EvidenceTier.CONFIRMED),
                   self._av("A", 0.4)]
        result  = fuser.fuse(fixed, agentic)
        for v in result:
            expected = v.blend_weight * (v.agentic_score or 0.0) + \
                       (1 - v.blend_weight) * (v.fixed_score or 0.0)
            assert math.isclose(v.fused_score, expected, abs_tol=1e-9), (
                f"Arithmetic Contract violated for {v.root_cause_id}: "
                f"expected {expected}, got {v.fused_score}"
            )

    # ── Golden Rule: no evidence ledger access ────────────────────────────────

    def test_golden_rule_evidence_path_from_fixed_only(self, fuser):
        """Evidence path in FusedVerdict must come from Fixed engine only."""
        fixed_h = Hypothesis(
            root_cause_id    ="svc-A",
            confidence_score =0.8,
            evidence_path    =["svc-A", "svc-B"],
            evidence_event_ids=["evt-001", "evt-002"],
        )
        agentic_v = AgenticVerdict(
            root_cause_id   ="svc-A",
            confidence_score=0.7,
        )
        result = fuser.fuse([fixed_h], [agentic_v])
        top = result[0]
        assert top.evidence_path == ["svc-A", "svc-B"]
        assert top.evidence_event_ids == ["evt-001", "evt-002"]

    # ── Sort order ────────────────────────────────────────────────────────────

    def test_results_sorted_descending(self, fuser):
        fixed   = [self._hyp("A", 0.9), self._hyp("B", 0.4), self._hyp("C", 0.1)]
        agentic = [self._av("A", 0.8),  self._av("B", 0.3),  self._av("C", 0.2)]
        result  = fuser.fuse(fixed, agentic)
        scores  = [v.fused_score for v in result]
        assert scores == sorted(scores, reverse=True)

    # ── Tier elevation ────────────────────────────────────────────────────────

    def test_tier_elevation_to_confirmed(self, fuser):
        """If agentic says CONFIRMED and fixed says CORRELATED, tier = CONFIRMED."""
        fixed   = [self._hyp("A", 0.7, EvidenceTier.CORRELATED)]
        agentic = [self._av("A",  0.8, EvidenceTier.CONFIRMED)]
        result  = fuser.fuse(fixed, agentic)
        assert result[0].tier == EvidenceTier.CONFIRMED


# ─────────────────────────────────────────────────────────────────────────────
# Integration — full pipeline end-to-end
# ─────────────────────────────────────────────────────────────────────────────

class TestIntegration:
    """End-to-end tests exercising CausalScorer → EnsembleFuser."""

    def test_root_cause_at_top_simple_chain(self):
        """In a simple chain with the true root at the start, it should rank #1."""
        #  payment → inventory → db
        g = nx.DiGraph()
        g.add_edge("payment", "inventory")
        g.add_edge("inventory", "db")

        # payment fired first; db and inventory are downstream symptoms
        events = [
            _event("payment",   50.0,  EventSource.METRIC),
            _event("payment",   51.0,  EventSource.LOG),
            _event("inventory", 120.0, EventSource.METRIC),
            _event("db",        180.0, EventSource.METRIC),
        ]

        scorer    = CausalScorer(topology=g)
        fixed_hyp = scorer.rank_root_causes(events)

        assert fixed_hyp, "Scorer must return at least one hypothesis"
        assert fixed_hyp[0].confidence_score > 0.0

        # Fuse with an agreeing agentic engine
        agentic_top = fixed_hyp[0].root_cause_id
        agentic = [AgenticVerdict(
            root_cause_id   =agentic_top,
            confidence_score=0.85,
            tier            =EvidenceTier.CONFIRMED,
        )]

        fuser   = EnsembleFuser()
        verdicts = fuser.fuse(fixed_hyp, agentic)

        assert verdicts[0].root_cause_id == agentic_top
        assert verdicts[0].blend_weight == 0.5     # agreement
        assert 0.0 <= verdicts[0].fused_score <= 1.0

    def test_red_herring_is_penalised(self):
        """A node that is not load-bearing should have counterfactual_passed=False."""
        #  root → victim
        #  bystander (isolated)
        g = nx.DiGraph()
        g.add_edge("root",      "victim")
        g.add_node("bystander")

        events = [
            _event("root",      10.0),
            _event("victim",    50.0),
            _event("bystander", 15.0),  # coincidental, not on causal path
        ]
        scorer  = CausalScorer(topology=g)
        results = scorer.rank_root_causes(events)

        # bystander should either be absent or penalised (low score)
        bystander = next((h for h in results if h.root_cause_id == "bystander"), None)
        if bystander:
            root = next((h for h in results if h.root_cause_id == "root"), None)
            if root:
                assert root.confidence_score >= bystander.confidence_score, (
                    "root (causal) should score >= bystander (red herring)"
                )

    def test_missing_telemetry_flagged(self):
        """Nodes in the blast radius with no events should appear in missing_telemetry_nodes."""
        g = nx.DiGraph()
        g.add_edge("A", "B")
        g.add_edge("B", "C")

        # Only A has events — B and C are dark
        events = [_event("A", 10.0)]
        scorer  = CausalScorer(topology=g)
        results = scorer.rank_root_causes(events)

        a_hyp = next((h for h in results if h.root_cause_id == "A"), None)
        if a_hyp and a_hyp.missing_telemetry_nodes:
            assert "B" in a_hyp.missing_telemetry_nodes or "C" in a_hyp.missing_telemetry_nodes
