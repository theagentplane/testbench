"""Vendor-neutral telemetry seam.

An MAS ``emit``s one ``Event`` after each model / tool / delegate step. The default sink
does nothing. An external observer (tokenops ledger, chronicle recorder) supplies its own
``EventSink`` — the ``Event`` type deliberately *resembles* generic agent telemetry but
imports nothing external.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from typing import Protocol, runtime_checkable

from .llm import Usage


@dataclass(frozen=True)
class Event:
    kind: str  # "model" | "tool" | "delegate"
    agent: str  # which agent/node emitted it
    model: str = ""
    signature: str = ""  # stable tag of the call, for loop/replay detection
    usage: Usage | None = None
    meta: dict[str, str] = field(default_factory=dict)


@runtime_checkable
class EventSink(Protocol):
    def emit(self, event: Event) -> None: ...


class NullSink:
    """Default no-op sink."""

    def emit(self, event: Event) -> None:  # noqa: D401 - trivial
        return None


class CollectingSink:
    """Keeps every event in memory. Useful in tests and demos."""

    def __init__(self) -> None:
        self.events: list[Event] = []

    def emit(self, event: Event) -> None:
        self.events.append(event)


class PrintSink:
    """Prints a compact one-line trace as the MAS runs."""

    def emit(self, event: Event) -> None:
        toks = event.usage.total_tokens if event.usage else 0
        print(f"  [{event.kind:8}] {event.agent:11} tokens={toks:<5} sig={event.signature}")


def signature(*parts: str) -> str:
    """Stable short hash of call inputs (role + prompt tail)."""

    digest = hashlib.sha1("|".join(parts).encode("utf-8")).hexdigest()
    return digest[:10]
