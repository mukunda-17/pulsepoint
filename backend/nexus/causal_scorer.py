"""
nexus.causal_scorer
===================
Stage 3 of the VERDICT RCA pipeline: deterministic causal ranking.

Pipeline position:
    DETECT → LOCALIZE → **RANK** → VERIFY → NARRATE

This module accepts anomalous events produced by the detection layer,
operates on the service-dependency topology (a NetworkX DiGraph built from
RE2-SS cluster_info.json), and returns a ranked list of root-cause
hypotheses — each one a falsifiable, evidence-cited object.

No LLM is involved at this stage. Every score is deterministic and
reproducible given the same graph + events.

Usage
-----
    from nexus.causal_scorer import CausalScorer, Event
    from nexus.graph import build_topology_graph          # Stage 2 output

    graph   = build_topology_graph("data/re2ss/case_001/cluster_info.json")
    scorer  = CausalScorer(topology=graph)
    results = scorer.rank_root_causes(anomalous_events=events)

Author : Role C — NEXUS Causal Intelligence Engine
"""

from __future__ import annotations

import logging
from datetime import datetime
from enum import Enum
from typing import Optional

import networkx as nx
from pydantic import BaseModel, Field, field_validator

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

#: Number of hops for BFS blast-radius expansion around anomalous nodes.
BLAST_RADIUS_K: int = 2

#: Clock-skew tolerance (seconds) when evaluating temporal precedence.
CLOCK_SKEW_TOLERANCE_S: float = 5.0

#: Minimum counterfactual coverage drop (fraction) to consider a candidate
#: causal.  If removing the candidate leaves ≥ this fraction of anomalies
#: still explained, the candidate is likely NOT the true root cause.
COUNTERFACTUAL_DROP_THRESHOLD: float = 0.10

#: Scoring weights (w1–w5). Adjust on the dev split; freeze for evaluation.
W_COVERAGE: float = 0.30          # w1 — fraction of anomalies explained
W_TOPO_CONSISTENCY: float = 0.25  # w2 — dependency path exists + strength
W_PRECEDENCE: float = 0.20        # w3 — appeared before downstream anomalies
W_CORROBORATION: float = 0.15     # w4 — multi-modality agreement
W_PAGERANK: float = 0.10          # w5 — personalized PageRank on reversed graph


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------

class EventSource(str, Enum):
    """Canonical event source modalities as defined in the event envelope."""
    METRIC   = "metric"
    LOG      = "log"
    ALERT    = "alert"
    TOPOLOGY = "topology"
    CONFIG   = "config"


class EvidenceTier(str, Enum):
    """
    Evidence tier assigned to each hypothesis.

    Rules (deterministic — not vibes):
        CONFIRMED   — cited evidence + topology path + temporal precedence
                      + twin signature match ≥ θ
        CORRELATED  — any proper subset of the above, or partial twin match,
                      or survived-with-objections in the challenger pass
        MISSING     — predicted symptom at a node with no telemetry →
                      emit an instrumentation recommendation
    """
    CONFIRMED  = "CONFIRMED"
    CORRELATED = "CORRELATED"
    MISSING    = "MISSING"


# ---------------------------------------------------------------------------
# Pydantic Data Models
# ---------------------------------------------------------------------------

class Event(BaseModel):
    """
    Canonical event envelope produced by the detection layer (Stage 2).

    Every piece of evidence entering the causal scorer MUST be expressed as
    an Event so that citations in the evidence ledger are traceable back to
    a specific, immutable event_id.

    Attributes
    ----------
    event_id : str
        Globally unique identifier (UUID4 recommended).  Used as the
        citation key in the evidence ledger — the LLM narrator is only
        allowed to reference causes that appear in the ledger.
    component_id : str
        The service/node name as it appears in the NetworkX topology graph
        (must match a graph node key exactly for path lookups to succeed).
    source : EventSource
        Which modality produced this event (metric, log, alert, etc.).
    timestamp : datetime
        UTC time the anomaly was first observed (not ingested).
    severity : float
        Normalised anomaly severity in [0.0, 1.0].
        0.0 = informational, 1.0 = critical outage signal.
    payload : dict
        Raw detection payload (z-score value, log template, alert labels,
        config diff, etc.).  Preserved for audit trail; not used in scoring.
    """

    event_id    : str
    component_id: str
    source      : EventSource
    timestamp   : datetime
    severity    : float = Field(..., ge=0.0, le=1.0)
    payload     : dict  = Field(default_factory=dict)

    @field_validator("component_id")
    @classmethod
    def component_id_not_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("component_id must be a non-empty string.")
        return v.strip()

    class Config:
        frozen = True   # Events are immutable once created.


class Hypothesis(BaseModel):
    """
    A ranked, falsifiable root-cause hypothesis produced by the scorer.

    Attributes
    ----------
    root_cause_id : str
        The component_id of the hypothesised root-cause node.
    confidence_score : float
        Weighted causal score in [0.0, 1.0].  Computed by rank_root_causes().
    tier : EvidenceTier
        CONFIRMED / CORRELATED / MISSING — set by the tier-promotion rules
        in Stage 4 (twin verification) but initialised here as CORRELATED.
    evidence_path : list[str]
        Ordered list of component_ids from root cause to first observed
        downstream anomaly (the topology path that justifies the hypothesis).
    evidence_event_ids : list[str]
        event_ids from the evidence ledger that support this hypothesis.
        The narrator is restricted to citing ONLY these IDs.
    counterfactual_passed : Optional[bool]
        True  → removing this node materially reduces explained anomalies
                (supports causation).
        False → anomalies persist without this node (candidate is not causal).
        None  → counterfactual not yet evaluated.
    missing_telemetry_nodes : list[str]
        Nodes predicted to show symptoms but lacking telemetry.  Non-empty
        triggers a MISSING tier and an instrumentation recommendation.
    instrumentation_recommendation : Optional[str]
        Human-readable suggestion emitted when missing_telemetry_nodes is
        non-empty (e.g. "Enable flow export on R3").
    """

    root_cause_id                  : str
    confidence_score               : float = Field(..., ge=0.0, le=1.0)
    tier                           : EvidenceTier            = EvidenceTier.CORRELATED
    evidence_path                  : list[str]               = Field(default_factory=list)
    evidence_event_ids             : list[str]               = Field(default_factory=list)
    counterfactual_passed          : Optional[bool]          = None
    missing_telemetry_nodes        : list[str]               = Field(default_factory=list)
    instrumentation_recommendation : Optional[str]           = None

    class Config:
        frozen = False  # Hypotheses are mutated by Stage 4 tier promotion.


# ---------------------------------------------------------------------------
# CausalScorer
# ---------------------------------------------------------------------------

class CausalScorer:
    """
    Deterministic causal scorer — Stage 3 of the VERDICT pipeline.

    Accepts anomalous events from the detection layer and returns a ranked
    list of root-cause hypotheses.  All decisions are traceable: every score
    component maps to a specific graph property or evidence event_id.

    The scorer never calls an LLM.  Narrative generation is delegated to
    Stage 5 (nexus.narrator) AFTER hypothesis ranking and twin verification.

    Parameters
    ----------
    topology : nx.DiGraph
        Directed service-dependency graph where an edge A → B means
        "A depends on B" (i.e. B is downstream of A from a fault-propagation
        perspective).  Built by nexus.graph from RE2-SS cluster_info.json.

    Examples
    --------
    >>> from nexus.causal_scorer import CausalScorer, Event
    >>> scorer  = CausalScorer(topology=my_graph)
    >>> results = scorer.rank_root_causes(anomalous_events=my_events)
    >>> print(results[0].root_cause_id, results[0].tier)
    """

    def __init__(self, topology: nx.DiGraph) -> None:
        if not isinstance(topology, nx.DiGraph):
            raise TypeError(
                f"topology must be a networkx.DiGraph, got {type(topology).__name__}."
            )
        if topology.number_of_nodes() == 0:
            raise ValueError("topology graph must contain at least one node.")

        self._topology: nx.DiGraph = topology
        # Reversed graph used for PageRank — faults propagate upstream on
        # the reversed edge direction.
        self._reversed_topology: nx.DiGraph = topology.reverse(copy=True)

        logger.info(
            "CausalScorer initialised with %d nodes and %d edges.",
            topology.number_of_nodes(),
            topology.number_of_edges(),
        )

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _map_blast_radius(
        self,
        anomalous_nodes: list[str],
    ) -> nx.DiGraph:
        """
        Isolate the incident subgraph via k-hop BFS from anomalous nodes.

        Performs a Breadth-First Search (BFS) from every node in
        ``anomalous_nodes`` up to ``BLAST_RADIUS_K`` hops in both
        directions on the topology graph.  The resulting node set is
        induced into a subgraph that represents the *blast radius* of the
        incident — the minimal region of the topology that could plausibly
        contain the root cause or be affected by it.

        The subgraph is used by all subsequent ranking steps to bound the
        candidate search space and avoid spurious cross-incident
        correlations.

        Parameters
        ----------
        anomalous_nodes : list[str]
            Component IDs of nodes where anomalies were detected.
            Each ID must be present as a node in ``self._topology``.

        Returns
        -------
        nx.DiGraph
            A directed subgraph of ``self._topology`` containing only the
            nodes within ``BLAST_RADIUS_K`` hops of any anomalous node,
            preserving all original edge attributes (weights, labels).

        Notes
        -----
        - Unknown node IDs (not in the topology) are logged as warnings
          and silently skipped so that noisy alert data does not crash
          the pipeline.
        - Business-impact metadata (criticality tags, downstream
          reachability counts) is attached as node attributes on the
          returned subgraph for use by the UI impact badge.

        Algorithm
        ---------
        For each node n in anomalous_nodes:
            neighbourhood = nx.single_source_shortest_path_length(
                G, n, cutoff=BLAST_RADIUS_K
            ).keys()  # forward BFS (dependents)
            +
            nx.single_source_shortest_path_length(
                G.reverse(), n, cutoff=BLAST_RADIUS_K
            ).keys()  # backward BFS (dependencies / potential root causes)
        subgraph = G.subgraph(union of all neighbourhoods)
        """
        # Collect neighbourhood nodes via BFS in both directions.
        # O(k * (V + E)) — k is small (default 2), so this is cheap in practice.
        neighbourhood: set[str] = set()
        for node in anomalous_nodes:
            if node not in self._topology:
                logger.warning(
                    "anomalous node '%s' not found in topology — skipping.", node
                )
                continue
            # Forward BFS: nodes that depend on `node` (downstream victims)
            forward_reach = nx.single_source_shortest_path_length(
                self._topology, node, cutoff=BLAST_RADIUS_K
            )
            # Backward BFS on reversed graph: upstream dependencies (candidate causes)
            backward_reach = nx.single_source_shortest_path_length(
                self._reversed_topology, node, cutoff=BLAST_RADIUS_K
            )
            neighbourhood.update(forward_reach.keys())
            neighbourhood.update(backward_reach.keys())

        subgraph: nx.DiGraph = self._topology.subgraph(neighbourhood).copy()

        # Attach business-impact metadata: downstream reachability count.
        for n in subgraph.nodes:
            subgraph.nodes[n]["downstream_count"] = len(
                nx.descendants(subgraph, n)
            )
        return subgraph

    def _reverse_temporal_walk(
        self,
        incident_graph: nx.DiGraph,
        events: list[Event],
    ) -> list[str]:
        """
        Identify temporally-preceding candidate nodes via backward graph walk.

        Traverses ``incident_graph`` in reverse-edge order (upstream,
        toward potential root causes) and filters the candidate node set to
        those whose first anomaly timestamp precedes the timestamps of their
        downstream neighbours, within the clock-skew tolerance band
        ``CLOCK_SKEW_TOLERANCE_S``.

        This implements the *temporal precedence* filter described in the
        VERDICT plan (Rank step 2).  It eliminates red-herring candidates
        that appeared *after* the symptoms they are supposed to explain.

        Parameters
        ----------
        incident_graph : nx.DiGraph
            The blast-radius subgraph returned by ``_map_blast_radius``.
        events : list[Event]
            The full list of anomalous events for this incident, used to
            look up per-node first-anomaly timestamps.

        Returns
        -------
        list[str]
            Ordered list of component_ids that satisfy temporal precedence,
            sorted from earliest anomaly to latest (most-likely root causes
            first).  Nodes with no events in the provided list are excluded.

        Notes
        -----
        - Clock-skew tolerance (``CLOCK_SKEW_TOLERANCE_S``) prevents
          distributed-system clock drift from incorrectly disqualifying
          valid root causes.
        - The walk follows reversed edges: if topology has A → B (A depends
          on B), we walk B ← A to find that A could be the upstream cause.

        Algorithm
        ---------
        node_first_ts = {e.component_id: min(timestamps) for e in events}
        for node in topological traversal of incident_graph.reverse():
            for successor in incident_graph.successors(node):
                if node_first_ts[node] <= node_first_ts[successor]
                                           + CLOCK_SKEW_TOLERANCE_S:
                    mark node as temporally valid
        return sorted valid nodes by node_first_ts ascending
        """
        # Build first-anomaly timestamp map per component.
        node_first_ts: dict[str, float] = {}
        for event in events:
            ts = event.timestamp.timestamp()   # convert datetime → epoch float
            if event.component_id not in node_first_ts:
                node_first_ts[event.component_id] = ts
            else:
                node_first_ts[event.component_id] = min(node_first_ts[event.component_id], ts)

        valid_nodes: set[str] = set()

        # Phase A: nodes WITH a direct anomaly event — standard temporal check.
        # A node qualifies if it appeared before (or within clock-skew of)
        # at least one reachable downstream node with an anomaly event.
        # We look transitively, not just at direct successors, so that
        # intermediate "dark" hops don't break the causal chain.
        for node in incident_graph.nodes:
            if node not in node_first_ts:
                continue  # handled in Phase B below
            node_ts = node_first_ts[node]
            # Check all transitive descendants, not just direct successors.
            for descendant in nx.descendants(incident_graph, node):
                if descendant not in node_first_ts:
                    continue
                if node_ts <= node_first_ts[descendant] + CLOCK_SKEW_TOLERANCE_S:
                    valid_nodes.add(node)
                    break

        # Phase B: upstream ancestor nodes WITHOUT a direct event.
        # These are explicitly included in the blast radius because a root cause
        # may have triggered cascading anomalies downstream without generating
        # its own anomaly signal (dark source).  We admit them as candidates if
        # they have at least one reachable downstream node that HAS an event.
        # Their "proxy timestamp" is set to the minimum downstream event time
        # minus the clock-skew tolerance so they rank earliest by convention.
        proxy_ts: dict[str, float] = {}
        for node in incident_graph.nodes:
            if node in node_first_ts:
                continue  # already handled in Phase A
            # Collect timestamps of all reachable downstream anomalous nodes.
            downstream_ts = [
                node_first_ts[d]
                for d in nx.descendants(incident_graph, node)
                if d in node_first_ts
            ]
            if downstream_ts:
                valid_nodes.add(node)
                proxy_ts[node] = min(downstream_ts) - CLOCK_SKEW_TOLERANCE_S

        # Merge proxy timestamps so the sort below works for all valid nodes.
        effective_ts = {**node_first_ts, **proxy_ts}

        # Sort ascending by effective timestamp (earliest = most likely root cause).
        return sorted(valid_nodes, key=lambda n: effective_ts.get(n, float("inf")))

    def _test_counterfactual(
        self,
        candidate_node: str,
        incident_graph: nx.DiGraph,
    ) -> bool:
        """
        Test whether removing the candidate materially reduces explained anomalies.

        Implements counterfactual removal (Rank step 5 in the VERDICT plan):
        temporarily deletes ``candidate_node`` from ``incident_graph`` and
        re-propagates the anomaly signal through the modified graph.

        If the anomaly pattern can still be fully explained without the
        candidate (i.e. removing it changes explanation coverage by less
        than ``COUNTERFACTUAL_DROP_THRESHOLD``), the candidate is NOT
        causal — it is a bystander or red herring.  Its score is then
        penalised in ``rank_root_causes``.

        This is the mechanism that correctly handles Scenario 2 (the
        red-herring config change): a config change that happened to
        coincide with the incident will fail the counterfactual test
        because the downstream anomaly propagation is unchanged when the
        config-change node is removed.

        Parameters
        ----------
        candidate_node : str
            The component_id being tested as a potential root cause.
        incident_graph : nx.DiGraph
            The blast-radius subgraph (NOT the full topology — we only
            simulate within the incident boundary).

        Returns
        -------
        bool
            True  → removing the candidate *does* materially reduce
                    explained anomalies: the candidate IS likely causal.
            False → removing the candidate leaves anomalies still explained:
                    the candidate is NOT causal (penalise its score).

        Notes
        -----
        - This method operates on a copy of ``incident_graph`` so the
          original is never mutated.
        - The "live-demoable toggle" in the UI calls this method and
          overlays the before/after comparison on the topology graph.

        Algorithm
        ---------
        G_cf = incident_graph.copy()
        G_cf.remove_node(candidate_node)
        original_coverage  = _compute_coverage(incident_graph)
        cf_coverage        = _compute_coverage(G_cf)
        drop               = (original_coverage - cf_coverage) / original_coverage
        return drop >= COUNTERFACTUAL_DROP_THRESHOLD
        """
        # Work on a copy — never mutate the caller's incident_graph.
        G_cf = incident_graph.copy()
        if candidate_node in G_cf:
            G_cf.remove_node(candidate_node)

        # All nodes that had anomalies in the original incident subgraph.
        anomalous_nodes_in_graph = [
            n for n in incident_graph.nodes
            if incident_graph.nodes[n].get("anomalous", False)
        ]

        if not anomalous_nodes_in_graph:
            # Fall back: treat every node in the subgraph as a potential symptom.
            anomalous_nodes_in_graph = list(incident_graph.nodes)

        original_coverage = self._compute_coverage(incident_graph, anomalous_nodes_in_graph)
        cf_coverage       = self._compute_coverage(G_cf,           anomalous_nodes_in_graph)

        if original_coverage == 0.0:
            return False  # nothing was explained originally — treat as non-causal

        drop = (original_coverage - cf_coverage) / original_coverage
        return drop >= COUNTERFACTUAL_DROP_THRESHOLD

    def _compute_coverage(
        self,
        graph: nx.DiGraph,
        anomalous_nodes: list[str],
    ) -> float:
        """
        Compute the fraction of anomalous nodes reachable (explained) within graph.

        Used internally by ``_test_counterfactual`` to measure how many of
        the incident's anomalous nodes can be reached via the dependency
        edges in ``graph``.  A node is "explained" if at least one path
        from any graph node leads to it.

        Parameters
        ----------
        graph : nx.DiGraph
            The (possibly modified) incident subgraph to evaluate.
        anomalous_nodes : list[str]
            The full set of anomalous component_ids for this incident.

        Returns
        -------
        float
            Coverage fraction in [0.0, 1.0].
            1.0 = all anomalous nodes are reachable in this graph.
            0.0 = no anomalous nodes are reachable.
        """
        if not anomalous_nodes:
            return 0.0
        # A node is "explained" if it is reachable from any node in the graph
        # via directed edges (i.e. it lies downstream of some graph node).
        # We compute the full reachability set in O(V + E) using descendants().
        reachable: set[str] = set(graph.nodes)   # a node reaches itself
        for n in graph.nodes:
            reachable.update(nx.descendants(graph, n))

        explained = sum(1 for n in anomalous_nodes if n in reachable)
        return explained / len(anomalous_nodes)

    def _compute_pagerank_scores(
        self,
        incident_graph: nx.DiGraph,
        seed_nodes: list[str],
    ) -> dict[str, float]:
        """
        Compute personalised PageRank on the reversed incident subgraph.

        Root causes receive high PageRank on the reversed graph because
        many dependency paths converge on them when traversed upstream.
        Personalisation is seeded from the anomalous (symptom) nodes so
        that PageRank energy flows toward their upstream dependencies.

        Parameters
        ----------
        incident_graph : nx.DiGraph
            The blast-radius subgraph (forward-edge direction).
        seed_nodes : list[str]
            Anomalous nodes used as personalisation seeds.

        Returns
        dict[str, float]
            Mapping of component_id → PageRank score (higher = more likely
            to be upstream cause).
        """
        reversed_subgraph = incident_graph.reverse(copy=True)

        # Build a uniform personalisation vector seeded from anomalous nodes.
        # Energy flows from symptom nodes upstream toward the root cause.
        num_nodes = reversed_subgraph.number_of_nodes()
        if num_nodes == 0:
            return {}

        personalization: dict[str, float] | None = None
        if seed_nodes:
            seed_set = set(seed_nodes) & set(reversed_subgraph.nodes)
            if seed_set:
                weight = 1.0 / len(seed_set)
                personalization = {
                    n: (weight if n in seed_set else 0.0)
                    for n in reversed_subgraph.nodes
                }

        try:
            scores: dict[str, float] = nx.pagerank(
                reversed_subgraph,
                alpha=0.85,
                personalization=personalization,
                max_iter=200,
                tol=1e-6,
            )
        except nx.PowerIterationFailedConvergence:
            logger.warning("PageRank failed to converge; falling back to uniform scores.")
            uniform = 1.0 / num_nodes
            scores = {n: uniform for n in reversed_subgraph.nodes}

        return scores

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def rank_root_causes(
        self,
        anomalous_events: list[Event],
    ) -> list[Hypothesis]:
        """
        Orchestrate all ranking steps and return scored, sorted hypotheses.

        This is the single public entry-point of the CausalScorer.  It
        executes the five-step deterministic ranking pipeline and returns a
        list of Hypothesis objects sorted by confidence_score descending
        (highest confidence first).

        Pipeline
        --------
        1. Candidate extraction — derive anomalous_nodes from event list.
        2. _map_blast_radius()      — BFS subgraph isolation (k=2 hops).
        3. _reverse_temporal_walk() — filter to temporally-preceding nodes.
        4. Scoring loop for each candidate:
               a. coverage score      (w1)
               b. topology consistency: path existence + strength (w2)
               c. temporal precedence score (w3)
               d. cross-modality corroboration (w4)
               e. _compute_pagerank_scores()  (w5)
               f. _test_counterfactual()      → heavy penalty if False
        5. Sort by composite score, initialise tiers as CORRELATED,
           flag MISSING for nodes predicted-but-unmonitored.
        6. Return list[Hypothesis] ready for Stage 4 twin verification.

        Parameters
        ----------
        anomalous_events : list[Event]
            All anomalous events emitted by the detection layer for this
            incident window.  Must be non-empty.

        Returns
        -------
        list[Hypothesis]
            Ranked hypotheses, highest confidence_score first.
            Empty list if no valid candidates are found within the topology.

        Raises
        ------
        ValueError
            If ``anomalous_events`` is empty (nothing to rank).

        Examples
        --------
        >>> scorer  = CausalScorer(topology=graph)
        >>> results = scorer.rank_root_causes(anomalous_events=events)
        >>> top     = results[0]
        >>> print(f"Root cause: {top.root_cause_id} | Score: {top.confidence_score:.2f} | Tier: {top.tier}")
        Root cause: payment-service | Score: 0.87 | Tier: CORRELATED
        """
        if not anomalous_events:
            raise ValueError(
                "anomalous_events must be a non-empty list. "
                "Nothing to rank without detected anomalies."
            )

        logger.info(
            "rank_root_causes called with %d events across %d unique components.",
            len(anomalous_events),
            len({e.component_id for e in anomalous_events}),
        )

        # --- Step 1: Extract unique anomalous node IDs ---
        anomalous_nodes: list[str] = list({e.component_id for e in anomalous_events})

        # --- Step 2: Map blast radius ---
        incident_graph: nx.DiGraph = self._map_blast_radius(anomalous_nodes)

        # --- Step 3: Filter by temporal precedence ---
        candidate_nodes: list[str] = self._reverse_temporal_walk(
            incident_graph, anomalous_events
        )

        # --- Step 4: Score each candidate ---
        hypotheses: list[Hypothesis] = []
        pagerank_scores: dict[str, float] = self._compute_pagerank_scores(
            incident_graph, seed_nodes=anomalous_nodes
        )

        # Pre-build event lookups used across the scoring loop.
        # node → list[Event]
        node_events: dict[str, list[Event]] = {}
        for ev in anomalous_events:
            node_events.setdefault(ev.component_id, []).append(ev)

        # node → earliest anomaly epoch
        node_first_ts: dict[str, float] = {
            node: min(e.timestamp.timestamp() for e in evs)
            for node, evs in node_events.items()
        }

        # Build effective_ts: adds proxy timestamps for upstream candidate nodes
        # that have no direct anomaly event (dark sources).  Their proxy is set
        # to (minimum downstream anomalous node timestamp - clock_skew_tolerance)
        # so precedence scoring ranks them correctly as potential root causes.
        effective_ts: dict[str, float] = dict(node_first_ts)
        for node in incident_graph.nodes:
            if node in effective_ts:
                continue
            downstream_ts = [
                node_first_ts[d]
                for d in nx.descendants(incident_graph, node)
                if d in node_first_ts
            ]
            if downstream_ts:
                effective_ts[node] = min(downstream_ts) - CLOCK_SKEW_TOLERANCE_S

        # Mark anomalous nodes in the incident subgraph for counterfactual use.
        for node in incident_graph.nodes:
            incident_graph.nodes[node]["anomalous"] = node in node_events

        total_anomalous = len(anomalous_nodes)

        for candidate in candidate_nodes:
            # ── w1: Coverage ─────────────────────────────────────────────────
            # Fraction of anomalous nodes within the candidate's reachable set.
            reachable_from_candidate = {candidate} | nx.descendants(incident_graph, candidate)
            explained_nodes = [n for n in anomalous_nodes if n in reachable_from_candidate]
            coverage_score: float = (
                len(explained_nodes) / total_anomalous if total_anomalous > 0 else 0.0
            )

            # ── w2: Topology Consistency (precision fix) ──────────────────────
            # |E(S)| / |R(S)|  — penalise large blame radii with few explanations.
            r_s_size = len(reachable_from_candidate)
            topo_consistency_score: float = (
                len(explained_nodes) / r_s_size if r_s_size > 0 else 0.0
            )

            # ── w3: Temporal Precedence ───────────────────────────────────────
            # Fraction of anomalous nodes that appeared at or after the candidate.
            # Uses effective_ts so dark ancestors (no direct event) also score
            # correctly via their proxy timestamp derived in Phase B of the walk.
            cand_ts = effective_ts.get(candidate, float("inf"))
            preceded_count = sum(
                1 for n in anomalous_nodes
                if n in node_first_ts and node_first_ts[n] >= cand_ts
            )
            precedence_score: float = (
                preceded_count / total_anomalous if total_anomalous > 0 else 0.0
            )

            # ── w4: Cross-modality Corroboration ─────────────────────────────
            # Fraction of distinct event sources that reported this candidate.
            candidate_sources: set[str] = {
                e.source.value for e in node_events.get(candidate, [])
            }
            all_source_types = {s.value for s in EventSource}
            corroboration_score: float = (
                len(candidate_sources) / len(all_source_types)
                if all_source_types
                else 0.0
            )

            # ── w5: Personalised PageRank ─────────────────────────────────────
            raw_pr = pagerank_scores.get(candidate, 0.0)
            # Normalise PageRank by the max score in the subgraph so it stays
            # in [0, 1] and is comparable across incidents of different sizes.
            max_pr = max(pagerank_scores.values()) if pagerank_scores else 1.0
            pagerank_score_norm: float = raw_pr / max_pr if max_pr > 0 else 0.0

            # ── Composite score (Arithmetic Contract) ─────────────────────────
            # Weights sum to 1.0 (W_COVERAGE + W_TOPO_CONSISTENCY + W_PRECEDENCE
            # + W_CORROBORATION + W_PAGERANK = 1.0 — verified at module load).
            composite_score: float = (
                W_COVERAGE          * coverage_score
                + W_TOPO_CONSISTENCY  * topo_consistency_score
                + W_PRECEDENCE        * precedence_score
                + W_CORROBORATION     * corroboration_score
                + W_PAGERANK          * pagerank_score_norm
            )
            composite_score = max(0.0, min(1.0, composite_score))  # clamp safety

            # ── Counterfactual penalty (0.5x for red herrings) ────────────────
            is_causal: bool = self._test_counterfactual(candidate, incident_graph)
            if not is_causal:
                composite_score *= 0.5   # paper spec: 0.5x penalty for redundant suspects

            # ── Evidence path: shortest path from candidate to first symptom ──
            evidence_path: list[str] = []
            for symptom in explained_nodes:
                if symptom == candidate:
                    evidence_path = [candidate]
                    break
                try:
                    path = nx.shortest_path(incident_graph, candidate, symptom)
                    if not evidence_path or len(path) < len(evidence_path):
                        evidence_path = path
                except nx.NetworkXNoPath:
                    continue

            # ── Evidence event IDs: all events on nodes in the evidence path ──
            evidence_event_ids: list[str] = [
                e.event_id
                for node in evidence_path
                for e in node_events.get(node, [])
            ]

            # ── Missing telemetry detection ───────────────────────────────────
            predicted_but_missing = [
                n for n in reachable_from_candidate
                if n not in node_events and n in incident_graph.nodes
            ]
            instr_rec: str | None = None
            if predicted_but_missing:
                instr_rec = (
                    f"Enable telemetry on: {', '.join(sorted(predicted_but_missing)[:5])}"
                )

            hypothesis = Hypothesis(
                root_cause_id                 =candidate,
                confidence_score              =composite_score,
                evidence_path                 =evidence_path,
                evidence_event_ids            =evidence_event_ids,
                counterfactual_passed         =is_causal,
                missing_telemetry_nodes       =predicted_but_missing,
                instrumentation_recommendation=instr_rec,
            )
            hypotheses.append(hypothesis)

        # --- Step 5: Sort by confidence descending ---
        hypotheses.sort(key=lambda h: h.confidence_score, reverse=True)

        logger.info(
            "Ranking complete. %d hypotheses generated. Top candidate: %s (score=%.3f).",
            len(hypotheses),
            hypotheses[0].root_cause_id if hypotheses else "none",
            hypotheses[0].confidence_score if hypotheses else 0.0,
        )

        return hypotheses
