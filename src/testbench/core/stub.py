"""Deterministic, offline LLMClient.

Routes on a ``ROLE:`` tag in the leading system message so one stub can serve every agent
in both MAS. Output and token counts are a pure function of the input — no network, no keys,
fully reproducible. This is what keeps CI free and release comparisons unbiased.
"""

from __future__ import annotations

from .corpus import FACTS
from .llm import LLMClient, Message, ModelResponse, Usage


def _est_tokens(text: str) -> int:
    return max(1, len(text) // 4)


def _role_of(messages: list[Message]) -> str:
    for m in messages:
        if m.role == "system" and m.content.startswith("ROLE:"):
            return m.content.split("\n", 1)[0][len("ROLE:") :].strip()
    return "generic"


def _first_task(messages: list[Message]) -> str:
    for m in messages:
        if m.role == "user" and not m.content.startswith(("FEEDBACK:", "DRAFT:")):
            return m.content
    return ""


class StubClient(LLMClient):
    def __init__(self, facts: dict[str, list[str]] | None = None) -> None:
        self._facts = facts or FACTS

    def complete(
        self,
        model: str,
        messages: list[Message],
        *,
        max_output_tokens: int | None = None,
    ) -> ModelResponse:
        role = _role_of(messages)
        text = self._respond(role, messages)
        if max_output_tokens is not None:
            text = text[: max_output_tokens * 4]
        usage = Usage(
            input_tokens=sum(_est_tokens(m.content) for m in messages),
            output_tokens=_est_tokens(text),
        )
        return ModelResponse(text=text, usage=usage, model=model)

    # --- per-role deterministic handlers -------------------------------------------------
    def _respond(self, role: str, messages: list[Message]) -> str:
        task = _first_task(messages)
        if role == "supervisor":
            return (
                "PLAN\n"
                "1. researcher: gather facts\n"
                "2. analyst: extract key points\n"
                "3. writer: draft the brief"
            )
        if role == "researcher":
            return self._research(task)
        if role == "analyst":
            source = _payload(messages, "SOURCE:") or task
            points = [ln.strip() for ln in source.splitlines() if ln.strip()]
            return "\n".join(f"- {p.lstrip('- ')}" for p in points[:4]) or "- (no findings)"
        if role == "writer":
            analysis = _payload(messages, "ANALYSIS:") or task
            return f"Brief: {task}\n\n{analysis}"
        if role == "generator":
            n = sum(1 for m in messages if m.role == "user" and m.content.startswith("FEEDBACK:"))
            markers = "".join(f" [addressed:{i + 1}]" for i in range(n))
            return f"Answer to '{task}': a concise, well-scoped response.{markers}"
        if role == "evaluator":
            draft = _payload(messages, "DRAFT:")
            addressed = draft.count("[addressed:")
            score = min(1.0, 0.5 + 0.2 * addressed)
            return f"SCORE: {score:.2f}\nFEEDBACK: be more specific and add one example"
        # generic deterministic fallback
        return f"[{role}] {task}"

    def _research(self, task: str) -> str:
        hits: list[str] = []
        for word in task.lower().replace("?", " ").split():
            for key, facts in self._facts.items():
                if key in word:
                    for f in facts:
                        if f not in hits:
                            hits.append(f)
        if not hits:
            hits = [f"Fact about '{task}': it is a well-understood topic with stable properties."]
        return "\n".join(hits)


def _payload(messages: list[Message], prefix: str) -> str:
    for m in reversed(messages):
        if m.role == "user" and m.content.startswith(prefix):
            return m.content[len(prefix) :].strip()
    return ""
