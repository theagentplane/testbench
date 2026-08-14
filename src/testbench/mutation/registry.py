"""Enumerate mutants of the neutral workloads, each labelled with the failure mode it
induces from the MAST taxonomy of multi-agent-system failures (Cemri et al., 2025).

The label makes an injected fault defensible: it is not an arbitrary bug but an instance
of a documented failure category. A tool's benchmark harness runs each labelled mutant
and records whether its test caught it (the mutant is expected to fail).
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from pathlib import Path

from testbench.mutation.operators import Mutant, mutate_source

_SRC = Path(__file__).resolve().parent.parent


class MASTMode(str, Enum):
    """The MAST failure categories our operators target."""

    TERMINATION = "unaware_of_termination_conditions"
    VERIFICATION = "no_or_incorrect_verification"
    TASK_SPEC = "disobey_task_specification"
    IGNORED_INPUT = "ignored_other_agents_input"
    OTHER = "other"


# module qualname -> (relative source path, importable package)
TARGET_MODULES: dict[str, tuple[str, str]] = {
    "evaluator_optimizer.loop": (
        "evaluator_optimizer/loop.py",
        "testbench.evaluator_optimizer",
    ),
    "orchestrator_workers.workers": (
        "orchestrator_workers/workers.py",
        "testbench.orchestrator_workers",
    ),
}


@dataclass(frozen=True)
class LabeledMutant:
    module: str  # e.g. "evaluator_optimizer.loop"
    package: str  # importable package for running the mutant
    mutant: Mutant
    mast: MASTMode
    expected: str = "fail"  # a faulty mutant should be caught (the test should fail)


def _label(module: str, mutant: Mutant) -> MASTMode:
    before = mutant.before
    if module.endswith("loop"):
        if mutant.operator == "SDL" and before.strip() == "break":
            return MASTMode.TERMINATION  # remove the loop's termination condition
        if mutant.operator == "ROR" and "score_threshold" in before:
            return MASTMode.TERMINATION  # flip the convergence check
        if mutant.operator == "COR" and "score" in before:
            return MASTMode.VERIFICATION  # weaken the accept condition
        return MASTMode.OTHER
    # orchestrator workers
    if mutant.operator == "SDL" and before.startswith("text = _call"):
        return MASTMode.IGNORED_INPUT  # discard a worker's produced output
    if mutant.operator == "SDL" and before.startswith("return {"):
        return MASTMode.IGNORED_INPUT  # drop a worker's result from the state
    if mutant.operator in ("ROR", "COR") and "state.get(" in before:
        return MASTMode.TASK_SPEC  # alter routing over the workers
    return MASTMode.OTHER


def enumerate_labeled(mast_only: bool = True) -> list[LabeledMutant]:
    """All labelled mutants of the target modules. With ``mast_only`` (default), keep
    only mutants that map to a named MAST category, which are the benchmark faults."""
    out: list[LabeledMutant] = []
    for module, (rel_path, package) in TARGET_MODULES.items():
        source = (_SRC / rel_path).read_text(encoding="utf-8")
        for mutant in mutate_source(source):
            mode = _label(module, mutant)
            if mast_only and mode is MASTMode.OTHER:
                continue
            out.append(LabeledMutant(module=module, package=package, mutant=mutant, mast=mode))
    return out


def source_of(module: str) -> str:
    """The original source of a target module."""
    rel_path, _ = TARGET_MODULES[module]
    return (_SRC / rel_path).read_text(encoding="utf-8")
