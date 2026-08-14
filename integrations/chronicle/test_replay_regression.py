"""Self-contained proof that chronicle records and replays a testbench MAS.

This is not part of the testbench's own suite (its pytest ``testpaths`` is ``tests``
only, and that suite must stay tool-agnostic). Run it explicitly:

    python -m pytest integrations/chronicle/test_replay_regression.py -q

It records the orchestrator-workers run to a temp fixture, then proves replay reproduces
it with zero model calls, and that a cut-point runs exactly one boundary live.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import chronicle
from chronicle import ReplayPlan
from chronicle_client import ChronicleClient

from testbench.core import LLMClient, ModelResponse, RunConfig, make_client
from testbench.evaluator_optimizer.loop import refine
from testbench.orchestrator_workers.graph import build_graph, initial_state

TASK = "What is token governance and why does it matter for agents?"
LOOP_TASK = "Explain token governance to a new engineer in two sentences."


class _Spy:
    def __init__(self, inner: LLMClient) -> None:
        self.inner = inner
        self.calls = 0

    def complete(self, model, messages, *, max_output_tokens=None) -> ModelResponse:
        self.calls += 1
        return self.inner.complete(model, messages, max_output_tokens=max_output_tokens)


def _run(client: LLMClient) -> dict:
    return build_graph(client, sink=None, cfg=RunConfig()).invoke(initial_state(TASK))


def test_record_then_replay_makes_no_model_calls(tmp_path):
    spy = _Spy(make_client(RunConfig()))
    client = ChronicleClient(spy)
    fixture = str(tmp_path / "brief-run")

    with chronicle.record("brief-run", export=fixture):
        recorded = _run(client)
    assert spy.calls == 4  # supervisor, researcher, analyst, writer

    spy.calls = 0
    with chronicle.replay_trace(fixture, ReplayPlan()):  # stub everything
        replayed = _run(client)
    assert spy.calls == 0  # served entirely from the fixture
    assert replayed["brief"] == recorded["brief"]  # deterministic reproduction


def test_cut_point_runs_only_the_target_boundary_live(tmp_path):
    spy = _Spy(make_client(RunConfig()))
    client = ChronicleClient(spy)
    fixture = str(tmp_path / "brief-run")

    with chronicle.record("brief-run", export=fixture):
        _run(client)

    spy.calls = 0
    with chronicle.replay_trace(fixture, ReplayPlan().live("writer", 1)) as session:
        _run(client)
        writer_out = session.captured_result("writer", 1)
    assert spy.calls == 1  # only the writer ran live
    assert writer_out.text.startswith("Brief:")


def test_looping_mas_replays_each_invocation_index(tmp_path):
    spy = _Spy(make_client(RunConfig()))
    client = ChronicleClient(spy)
    fixture = str(tmp_path / "refine-run")

    with chronicle.record("refine-run", export=fixture):
        recorded = refine(LOOP_TASK, client, sink=None, cfg=RunConfig())
    # 3 rounds: generator + evaluator each called 3 times.
    assert spy.calls == 6
    assert recorded.iterations == 3

    spy.calls = 0
    with chronicle.replay_trace(fixture, ReplayPlan()):
        replayed = refine(LOOP_TASK, client, sink=None, cfg=RunConfig())
    assert spy.calls == 0
    assert replayed.answer == recorded.answer
    assert replayed.score == recorded.score


def test_cut_point_targets_a_single_invocation(tmp_path):
    spy = _Spy(make_client(RunConfig()))
    client = ChronicleClient(spy)
    fixture = str(tmp_path / "refine-run")

    with chronicle.record("refine-run", export=fixture):
        refine(LOOP_TASK, client, sink=None, cfg=RunConfig())

    # Run only the generator's 2nd attempt live; the other five calls stay stubbed.
    spy.calls = 0
    with chronicle.replay_trace(fixture, ReplayPlan().live("generator", 2)) as session:
        refine(LOOP_TASK, client, sink=None, cfg=RunConfig())
        second_draft = session.captured_result("generator", 2)
    assert spy.calls == 1
    assert second_draft is not None
