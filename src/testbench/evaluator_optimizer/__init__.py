"""MAS-2 — Evaluator-Optimizer (native Generator + Evaluator refine loop)."""

from .loop import refine
from .messages import Critique, Result

__all__ = ["refine", "Result", "Critique"]
