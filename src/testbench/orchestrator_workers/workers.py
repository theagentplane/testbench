"""Supervisor + three specialist worker nodes.

Each node makes exactly one model call through the injected ``LLMClient`` and emits one
``Event``. The supervisor owns routing; workers write their result and return to it.
"""

from __future__ import annotations

from ..core import Event, EventSink, LLMClient, Message, RunConfig, signature
from .state import ResearchState

# A node returns a partial state update (each node writes distinct keys, so no reducer needed).
StateUpdate = dict[str, str]


def _call(
    client: LLMClient,
    sink: EventSink,
    *,
    role: str,
    model: str,
    user: str,
    extra: list[tuple[str, str]] | None = None,
    kind: str = "model",
) -> str:
    # Shared helper: every agent makes its one model call here. This single
    # `client.complete(...)` line is the one decision point an external observer can
    # wrap to record or meter the call, without the agent knowing about it.
    messages = [Message("system", f"ROLE: {role}"), Message("user", user)]
    for label, value in extra or []:
        messages.append(Message("user", f"{label}\n{value}"))
    resp = client.complete(model, messages)
    sink.emit(
        Event(
            kind=kind,
            agent=role,
            model=resp.model,
            signature=signature(role, user[-64:]),
            usage=resp.usage,
        )
    )
    return resp.text


def supervisor_node(
    state: ResearchState, client: LLMClient, sink: EventSink, cfg: RunConfig
) -> StateUpdate:
    """Supervisor: the router. On its first visit it asks the model for a plan, then on
    every visit it picks the next unfinished worker (researcher -> analyst -> writer)
    and finally FINISH. It makes its one model call only once (to plan)."""
    plan = state.get("plan") or ""
    if not plan:
        plan = _call(
            client, sink, role="supervisor", model=cfg.model_supervisor, user=state["task"]
        )
    # route to the first unfinished worker, then FINISH
    if not state.get("research"):
        nxt = "researcher"
    elif not state.get("analysis"):
        nxt = "analyst"
    elif not state.get("brief"):
        nxt = "writer"
    else:
        nxt = "FINISH"
    # a delegate event marks the hand-off decision
    if nxt != "FINISH":
        sink.emit(Event(kind="delegate", agent="supervisor", signature=signature("route", nxt)))
    return {"plan": plan, "next": nxt}


def researcher_node(
    state: ResearchState, client: LLMClient, sink: EventSink, cfg: RunConfig
) -> StateUpdate:
    """Researcher: gathers raw facts about the task from the model. Writes `research`."""
    text = _call(client, sink, role="researcher", model=cfg.model_worker, user=state["task"])
    return {"research": text}


def analyst_node(
    state: ResearchState, client: LLMClient, sink: EventSink, cfg: RunConfig
) -> StateUpdate:
    """Analyst: turns the researcher's raw facts (passed in as SOURCE) into a few key
    points. Writes `analysis`."""
    text = _call(
        client,
        sink,
        role="analyst",
        model=cfg.model_worker,
        user=state["task"],
        extra=[("SOURCE:", state["research"])],
    )
    return {"analysis": text}


def writer_node(
    state: ResearchState, client: LLMClient, sink: EventSink, cfg: RunConfig
) -> StateUpdate:
    """Writer: composes the final brief from the analyst's key points (passed in as
    ANALYSIS). Writes `brief`, the MAS output."""
    text = _call(
        client,
        sink,
        role="writer",
        model=cfg.model_worker,
        user=state["task"],
        extra=[("ANALYSIS:", state["analysis"])],
    )
    return {"brief": text}


def route(state: ResearchState) -> str:
    return state["next"]
