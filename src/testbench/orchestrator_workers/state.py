"""Typed graph state for the orchestrator-workers MAS."""

from __future__ import annotations

from typing import TypedDict


class ResearchState(TypedDict):
    task: str
    plan: str
    research: str
    analysis: str
    brief: str
    next: str  # "researcher" | "analyst" | "writer" | "FINISH"
