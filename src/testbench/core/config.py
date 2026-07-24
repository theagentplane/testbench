"""Run configuration + client factory shared by both MAS."""

from __future__ import annotations

from dataclasses import dataclass

from .llm import LLMClient


@dataclass
class RunConfig:
    # model ids (stub ignores them; live providers use them)
    model_supervisor: str = "stub-supervisor"
    model_worker: str = "stub-worker"
    model_generator: str = "stub-generator"
    model_evaluator: str = "stub-evaluator"
    # MAS-2 loop controls
    max_iters: int = 3
    score_threshold: float = 0.8
    # execution
    live: bool = False

    def for_live(self) -> RunConfig:
        """Return a copy with real model ids, used when --live is passed."""

        return RunConfig(
            model_supervisor="gpt-4o-mini",
            model_worker="gpt-4o-mini",
            model_generator="gpt-4o-mini",
            model_evaluator="gpt-4o-mini",
            max_iters=self.max_iters,
            score_threshold=self.score_threshold,
            live=True,
        )


def make_client(config: RunConfig) -> LLMClient:
    if config.live:
        from .providers import OpenAIClient

        return OpenAIClient()
    from .stub import StubClient

    return StubClient()
