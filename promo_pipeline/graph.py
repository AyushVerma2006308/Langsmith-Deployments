"""LangGraph graph wiring — phase gating, parallelism, and sequencing."""
from langgraph.graph import StateGraph, END
from state import PipelineState

from nodes.phase1 import (
    run_a1, run_a2, run_a3, run_a4, run_a5, run_a6, run_a7,
)
from nodes.phase2a import run_phase2a
from nodes.phase2b import run_phase2b
from nodes.phase3 import run_phase3_web, run_d5, run_d13
from nodes.phase4 import run_phase4
from nodes.phase5 import run_phase5
from nodes.phase6_11 import (
    run_phase6, run_phase7, run_phase8,
    run_phase9, run_phase10, run_phase11,
)
from nodes.output import assemble_dossier


def build_graph() -> StateGraph:
    g = StateGraph(PipelineState)

    # ── Phase 1: sequential A1 → A2 → A3/A4 → A5 → A6/A7 ──
    g.add_node("a1", run_a1)
    g.add_node("a2", run_a2)
    g.add_node("a3", run_a3)
    g.add_node("a4", run_a4)
    g.add_node("a5", run_a5)
    g.add_node("a6", run_a6)
    g.add_node("a7", run_a7)
    g.add_node("fan_out", lambda s: {})  # synchronization node

    g.set_entry_point("a1")
    g.add_edge("a1", "a2")
    g.add_edge("a2", "a3")
    g.add_edge("a2", "a4")   # A3 and A4 can be parallel after A2
    g.add_edge("a3", "a6")   # A6 needs A2 (already done)
    g.add_edge("a4", "a5")   # A5 depends on A4
    g.add_edge("a5", "a7")   # A7 needs A2 (already done)
    g.add_edge(["a6", "a7"], "fan_out")

    # ── Fan-out: Phases 2a, 2b, 3, 4 run in PARALLEL ──
    g.add_node("phase2a", run_phase2a)
    g.add_node("phase2b", run_phase2b)
    g.add_node("phase3_web", run_phase3_web)
    g.add_node("phase4", run_phase4)

    g.add_edge("fan_out", "phase2a")
    g.add_edge("fan_out", "phase2b")
    g.add_edge("fan_out", "phase3_web")
    g.add_edge("fan_out", "phase4")

    # ── Phase 3 continued: D5 needs D1+D2, D13 needs D1-D12 ──
    g.add_node("d5", run_d5)
    g.add_node("d13", run_d13)
    g.add_edge("phase3_web", "d5")
    g.add_edge("d5", "d13")

    # ── Join all parallel phases ──
    g.add_node("join_phases", lambda s: {})
    g.add_edge(["phase2a", "phase2b", "d13", "phase4"], "join_phases")

    # ── Phase 5: Contact discovery + enrichment ──
    g.add_node("phase5", run_phase5)
    g.add_edge("join_phases", "phase5")

    # ── Phases 6–11: Inference chain (sequential) ──
    g.add_node("phase6", run_phase6)
    g.add_node("phase7", run_phase7)
    g.add_node("phase8", run_phase8)
    g.add_node("phase9", run_phase9)
    g.add_node("phase10", run_phase10)
    g.add_node("phase11", run_phase11)

    g.add_edge("phase5", "phase6")
    g.add_edge("phase6", "phase7")
    g.add_edge("phase7", "phase8")
    g.add_edge("phase8", "phase9")
    g.add_edge("phase9", "phase10")
    g.add_edge("phase10", "phase11")

    # ── Output ──
    g.add_node("assemble", assemble_dossier)
    g.add_edge("phase11", "assemble")
    g.add_edge("assemble", END)

    return g


# Compile once
pipeline = build_graph().compile()
