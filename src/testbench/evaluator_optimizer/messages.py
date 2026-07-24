"""Tiny, self-contained A2A-style envelope passed between Generator and Evaluator.

Deliberately independent of any framework (and of tokenops/chronicle). Just enough to make
the two-agent hand-off explicit and inspectable.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class AgentMessage:
    sender: str  # "generator" | "evaluator"
    recipient: str
    content: str


@dataclass(frozen=True)
class Critique:
    score: float
    feedback: str


@dataclass(frozen=True)
class Result:
    answer: str
    score: float
    iterations: int
