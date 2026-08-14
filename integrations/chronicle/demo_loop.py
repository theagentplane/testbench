"""Record + replay the *looping* MAS (evaluator-optimizer) with chronicle.

    python integrations/chronicle/demo_loop.py

This MAS retries: generate a draft, score it, and if the score is too low feed the
critique back and generate again (up to 3 rounds). So the ``generator`` and ``evaluator``
boundaries are each hit several times. Chronicle keeps them apart by *invocation index*:
generator@1, generator@2, generator@3 are distinct recorded calls.

The same ``ChronicleClient`` from the first demo is reused with no changes: it does not
care which MAS is running, only that model calls go through ``LLMClient.complete``.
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

TASK = "Explain token governance to a new engineer in two sentences."
FIXTURE = str(Path(__file__).resolve().parent / ".fixtures" / "refine-run")


class CountingClient:
    """Forwards every call, counting how many really reach the model."""

    def __init__(self, inner: LLMClient) -> None:
        self.inner = inner
        self.calls = 0

    def complete(self, model, messages, *, max_output_tokens=None) -> ModelResponse:
        self.calls += 1
        return self.inner.complete(model, messages, max_output_tokens=max_output_tokens)


def main() -> None:
    spy = CountingClient(make_client(RunConfig()))
    client = ChronicleClient(spy)

    # ---- Phase 1: RECORD (the loop runs until the score passes 0.8) -------------------
    spy.calls = 0
    with chronicle.record("refine-run", export=FIXTURE):
        result = refine(TASK, client, sink=None, cfg=RunConfig())
    print("1) RECORD")
    print(f"   real model calls: {spy.calls}   (generator x3 + evaluator x3)")
    print(f"   iterations       : {result.iterations}   final score: {result.score:.2f}")
    print(f"   fixture written  : {FIXTURE}\n")

    # ---- Phase 2: REPLAY (stub everything) -------------------------------------------
    spy.calls = 0
    with chronicle.replay_trace(FIXTURE, ReplayPlan()):
        replayed = refine(TASK, client, sink=None, cfg=RunConfig())
    print("2) REPLAY (all boundaries stubbed)")
    print(f"   real model calls: {spy.calls}   <- zero: the whole loop is served from the fixture")
    print(
        "   same result      : "
        f"{replayed.answer == result.answer and replayed.score == result.score}\n"
    )

    # ---- Phase 3: CUT-POINT on ONE invocation (the 2nd draft only) -------------------
    spy.calls = 0
    plan = ReplayPlan().live("generator", 2)  # only generator's 2nd attempt runs live
    with chronicle.replay_trace(FIXTURE, plan) as session:
        refine(TASK, client, sink=None, cfg=RunConfig())
        second_draft = session.captured_result("generator", 2)
    print("3) CUT-POINT (generator@2 live, everything else stubbed)")
    print(f"   real model calls: {spy.calls}   <- only the 2nd draft")
    print(f"   generator@2 out : {second_draft.text!r}")


if __name__ == "__main__":
    main()
