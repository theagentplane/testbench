"""Static, deterministic knowledge for the offline StubClient.

Small on purpose. The default sample task ("token governance") hits real facts; any other
task falls back to deterministic filler so runs stay reproducible without a network.
"""

from __future__ import annotations

FACTS: dict[str, list[str]] = {
    "token": [
        "Tokens are the unit of both cost and latency in LLM systems.",
        "Uncapped agent loops can spend unbounded tokens before a human notices.",
    ],
    "governance": [
        "Governance means measuring, attributing, and capping spend per run.",
        "A control plane can enforce budgets without changing agent code.",
    ],
    "agent": [
        "Multi-agent systems delegate subtasks, which compounds token spend.",
        "Delegation makes per-run cost attribution harder to reason about.",
    ],
    "replay": [
        "Record-and-replay turns a production failure into a committed regression test.",
        "Deterministic replay re-runs a fix without live LLM calls.",
    ],
}
