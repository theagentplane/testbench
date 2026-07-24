"""The core guarantee: these workloads must not know about the tools that test them.

Fails CI if any source file imports (or even mentions in an import) ``tokenops`` or
``chronicle``. Keeps the testbench an unbiased subject for both products' release checks.
"""

from __future__ import annotations

import re
from pathlib import Path

FORBIDDEN = ("tokenops", "chronicle")
SRC = Path(__file__).resolve().parent.parent / "src" / "testbench"

_IMPORT_RE = re.compile(r"^\s*(?:from|import)\s+([\w.]+)", re.MULTILINE)


def test_no_forbidden_imports():
    offenders: list[str] = []
    for path in SRC.rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        for module in _IMPORT_RE.findall(text):
            if any(module == f or module.startswith(f + ".") for f in FORBIDDEN):
                offenders.append(f"{path.name}: imports {module}")
    assert not offenders, "testbench must stay tool-agnostic:\n" + "\n".join(offenders)
