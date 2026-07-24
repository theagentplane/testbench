"""The evaluator-optimizer control loop.

Generate → evaluate → (if below threshold) feed the critique back and regenerate. Stops at
``score >= threshold`` or after ``max_iters`` — the MAS enforces only its own hard cap,
staying agnostic to any external governor.
"""

from __future__ import annotations

from ..core import EventSink, LLMClient, NullSink, RunConfig
from .agents import Evaluator, Generator
from .messages import Result


def refine(
    task: str,
    client: LLMClient,
    sink: EventSink | None = None,
    cfg: RunConfig | None = None,
) -> Result:
    sink = sink or NullSink()
    cfg = cfg or RunConfig()
    generator = Generator(client, sink, cfg)
    evaluator = Evaluator(client, sink, cfg)

    feedback: list[str] = []
    best: Result | None = None

    for i in range(cfg.max_iters):
        draft = generator.generate(task, feedback)
        critique = evaluator.evaluate(task, draft)
        if best is None or critique.score > best.score:
            best = Result(answer=draft, score=critique.score, iterations=i + 1)
        if critique.score >= cfg.score_threshold:
            break
        feedback.append(critique.feedback)

    assert best is not None  # max_iters >= 1
    return best
