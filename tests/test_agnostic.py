"""Agnosticism of *agent* modules — TokenOps attaches at entrypoints only.

Workers / graph / loop / agents must not import tokenops or chronicle.
Entrypoints (``*/run.py``) and ``core/tokenops_bridge.py`` may.
"""

from __future__ import annotations

import re
from pathlib import Path

FORBIDDEN = ("tokenops", "chronicle")
SRC = Path(__file__).resolve().parent.parent / "src" / "testbench"

# Additive TokenOps lives here; agent shape stays free of governance imports.
ALLOWED = {
    SRC / "core" / "tokenops_bridge.py",
    SRC / "orchestrator_workers" / "run.py",
    SRC / "evaluator_optimizer" / "run.py",
}

_IMPORT_RE = re.compile(r"^\s*(?:from|import)\s+([\w.]+)", re.MULTILINE)


def test_agent_modules_stay_tool_agnostic():
    offenders: list[str] = []
    for path in SRC.rglob("*.py"):
        if path in ALLOWED:
            continue
        text = path.read_text(encoding="utf-8")
        for module in _IMPORT_RE.findall(text):
            if any(module == f or module.startswith(f + ".") for f in FORBIDDEN):
                offenders.append(f"{path.relative_to(SRC)}: imports {module}")
    assert not offenders, "agent modules must stay tool-agnostic:\n" + "\n".join(offenders)
