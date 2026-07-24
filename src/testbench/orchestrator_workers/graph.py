"""Wire the supervisor + workers into a LangGraph ``StateGraph``.

Canonical supervisor pattern: every worker returns to the supervisor, which routes via a
conditional edge until all three results exist, then ends.
"""

from __future__ import annotations

from functools import partial
from typing import Any

from langgraph.graph import END, StateGraph

from ..core import EventSink, LLMClient, NullSink, RunConfig
from . import workers
from .state import ResearchState


def build_graph(
    client: LLMClient, sink: EventSink | None = None, cfg: RunConfig | None = None
) -> Any:
    sink = sink or NullSink()
    cfg = cfg or RunConfig()

    g = StateGraph(ResearchState)
    g.add_node("supervisor", partial(workers.supervisor_node, client=client, sink=sink, cfg=cfg))
    g.add_node("researcher", partial(workers.researcher_node, client=client, sink=sink, cfg=cfg))
    g.add_node("analyst", partial(workers.analyst_node, client=client, sink=sink, cfg=cfg))
    g.add_node("writer", partial(workers.writer_node, client=client, sink=sink, cfg=cfg))

    g.set_entry_point("supervisor")
    g.add_conditional_edges(
        "supervisor",
        workers.route,
        {"researcher": "researcher", "analyst": "analyst", "writer": "writer", "FINISH": END},
    )
    for worker in ("researcher", "analyst", "writer"):
        g.add_edge(worker, "supervisor")

    return g.compile()


def initial_state(task: str) -> ResearchState:
    return ResearchState(
        task=task, plan="", research="", analysis="", brief="", next=""
    )
