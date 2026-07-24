"""Vendor-neutral LLM seam.

An MAS depends only on the ``LLMClient`` Protocol below. A deterministic ``StubClient``
(offline) or a live provider satisfies it — and so does any external wrapper (e.g. a
tokenops metering shim or a chronicle recorder). The MAS never imports a concrete provider.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol, runtime_checkable


@dataclass(frozen=True)
class Message:
    """A single chat message. ``role`` is "system" | "user" | "assistant"."""

    role: str
    content: str


@dataclass(frozen=True)
class Usage:
    """Token usage, normalized to OpenTelemetry GenAI field names."""

    input_tokens: int = 0
    output_tokens: int = 0
    cached_tokens: int = 0
    reasoning_tokens: int = 0

    @property
    def total_tokens(self) -> int:
        return self.input_tokens + self.output_tokens


@dataclass(frozen=True)
class ModelResponse:
    text: str
    usage: Usage
    model: str


@runtime_checkable
class LLMClient(Protocol):
    """The only model-facing dependency an MAS has."""

    def complete(
        self,
        model: str,
        messages: list[Message],
        *,
        max_output_tokens: int | None = None,
    ) -> ModelResponse: ...
