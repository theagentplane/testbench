from __future__ import annotations

from testbench.orchestrator_workers import build_graph, initial_state


def test_produces_brief(client, sink, cfg):
    graph = build_graph(client, sink, cfg)
    final = graph.invoke(initial_state("What is token governance?"))
    assert final["research"]
    assert final["analysis"]
    assert final["brief"].startswith("Brief:")


def test_emits_event_per_step(client, sink, cfg):
    graph = build_graph(client, sink, cfg)
    graph.invoke(initial_state("What is token governance?"))
    agents = [e.agent for e in sink.events]
    # supervisor plan + 3 delegate hand-offs + 3 worker model calls
    assert "researcher" in agents and "analyst" in agents and "writer" in agents
    assert any(e.kind == "delegate" for e in sink.events)
    assert all(e.usage is None or e.usage.total_tokens > 0 for e in sink.events)


def test_deterministic(client, sink, cfg):
    g = build_graph(client, sink, cfg)
    a = g.invoke(initial_state("What is token governance?"))["brief"]
    b = g.invoke(initial_state("What is token governance?"))["brief"]
    assert a == b
