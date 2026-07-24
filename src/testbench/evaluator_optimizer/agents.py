"""The two agents: a Generator that drafts and an Evaluator that scores + critiques."""

from __future__ import annotations

from ..core import Event, EventSink, LLMClient, Message, RunConfig, signature
from .messages import Critique


class Generator:
    def __init__(self, client: LLMClient, sink: EventSink, cfg: RunConfig) -> None:
        self._client = client
        self._sink = sink
        self._cfg = cfg

    def generate(self, task: str, feedback: list[str]) -> str:
        messages = [Message("system", "ROLE: generator"), Message("user", task)]
        messages += [Message("user", f"FEEDBACK: {f}") for f in feedback]
        resp = self._client.complete(self._cfg.model_generator, messages)
        self._sink.emit(
            Event(
                kind="model",
                agent="generator",
                model=resp.model,
                signature=signature("generator", task, str(len(feedback))),
                usage=resp.usage,
            )
        )
        return resp.text


class Evaluator:
    def __init__(self, client: LLMClient, sink: EventSink, cfg: RunConfig) -> None:
        self._client = client
        self._sink = sink
        self._cfg = cfg

    def evaluate(self, task: str, draft: str) -> Critique:
        messages = [
            Message("system", "ROLE: evaluator"),
            Message("user", task),
            Message("user", f"DRAFT: {draft}"),
        ]
        resp = self._client.complete(self._cfg.model_evaluator, messages)
        self._sink.emit(
            Event(
                kind="model",
                agent="evaluator",
                model=resp.model,
                signature=signature("evaluator", draft[-64:]),
                usage=resp.usage,
            )
        )
        return _parse_critique(resp.text)


def _parse_critique(text: str) -> Critique:
    score = 0.0
    feedback = ""
    for line in text.splitlines():
        line = line.strip()
        if line.upper().startswith("SCORE:"):
            try:
                score = float(line.split(":", 1)[1].strip())
            except ValueError:
                score = 0.0
        elif line.upper().startswith("FEEDBACK:"):
            feedback = line.split(":", 1)[1].strip()
    return Critique(score=score, feedback=feedback)
