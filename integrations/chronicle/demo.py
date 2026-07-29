"""Record a testbench MAS run with chronicle, then replay it and cut-point test a fix.

Run it:

    python integrations/chronicle/demo.py

Nothing in ``src/testbench`` imports chronicle. This script wires the two together from
the outside: it wraps the testbench's ``LLMClient`` with ``ChronicleClient`` and drives
the unchanged orchestrator-workers MAS.

The three phases print how many times the *real* model client was actually called, which
is the whole point: replay reproduces the run with zero model calls.
"""

from __future__ import annotations

import sys
from pathlib import Path

# Make "chronicle_client" importable whether run from the repo root or this folder.
sys.path.insert(0, str(Path(__file__).resolve().parent))

import chronicle
from chronicle import ReplayPlan

from chronicle_client import ChronicleClient
from testbench.core import LLMClient, Message, ModelResponse, RunConfig, make_client
from testbench.orchestrator_workers.graph import build_graph, initial_state

TASK = "What is token governance and why does it matter for agents?"
FIXTURE = str(Path(__file__).resolve().parent / ".fixtures" / "brief-run")


class CountingClient:
    """A see-through spy: forwards every call, but counts how many really happen."""

    def __init__(self, inner: LLMClient) -> None:
        self.inner = inner
        self.calls = 0

    def complete(self, model, messages, *, max_output_tokens=None) -> ModelResponse:
        self.calls += 1
        return self.inner.complete(model, messages, max_output_tokens=max_output_tokens)


def run_mas(client: LLMClient) -> dict:
    graph = build_graph(client, sink=None, cfg=RunConfig())
    return graph.invoke(initial_state(TASK))


def main() -> None:
    # Real (offline, deterministic) client -> counter -> chronicle recorder.
    spy = CountingClient(make_client(RunConfig()))
    client = ChronicleClient(spy)

    # ---- Phase 1: RECORD -------------------------------------------------------------
    spy.calls = 0
    with chronicle.record("brief-run", export=FIXTURE):
        recorded = run_mas(client)
    print("1) RECORD")
    print(f"   real model calls: {spy.calls}")
    print(f"   fixture written : {FIXTURE}")
    print(f"   brief starts    : {recorded['brief'].splitlines()[0]!r}\n")

    # ---- Phase 2: REPLAY (stub everything) -------------------------------------------
    spy.calls = 0
    with chronicle.replay_trace(FIXTURE, ReplayPlan()):  # default: stub all
        replayed = run_mas(client)
    print("2) REPLAY (all boundaries stubbed)")
    print(f"   real model calls: {spy.calls}   <- zero: served from the fixture")
    print(f"   identical brief : {replayed['brief'] == recorded['brief']}\n")

    # ---- Phase 3: CUT-POINT (run only the writer live) -------------------------------
    spy.calls = 0
    plan = ReplayPlan().live("writer", 1)  # writer runs live; everything upstream stubbed
    with chronicle.replay_trace(FIXTURE, plan) as session:
        run_mas(client)
        writer_out = session.captured_result("writer", 1)
    print("3) CUT-POINT (writer live, upstream stubbed)")
    print(f"   real model calls: {spy.calls}   <- only the writer")
    print(f"   writer live out : {writer_out.text.splitlines()[0]!r}")


if __name__ == "__main__":
    main()
