from __future__ import annotations

from testbench.evaluator_optimizer import refine


def test_converges_within_cap(client, sink, cfg):
    result = refine("Explain token governance.", client, sink, cfg)
    assert result.score >= cfg.score_threshold
    assert result.iterations <= cfg.max_iters


def test_one_model_event_per_agent_per_iter(client, sink, cfg):
    result = refine("Explain token governance.", client, sink, cfg)
    model_events = [e for e in sink.events if e.kind == "model"]
    # one generator + one evaluator call per iteration
    assert len(model_events) == 2 * result.iterations
    assert {e.agent for e in model_events} == {"generator", "evaluator"}


def test_deterministic(client, cfg):
    a = refine("Explain token governance.", client, None, cfg)
    b = refine("Explain token governance.", client, None, cfg)
    assert (a.answer, a.score, a.iterations) == (b.answer, b.score, b.iterations)
