"""The mutation engine produces valid, single-location mutants of the neutral workloads.

This suite imports no external tool; it exercises the operator engine on the real
workload source (the loop and the orchestrator), so faults are injected at genuine
locations.
"""

from __future__ import annotations

import ast
from pathlib import Path

from testbench.mutation import mutate_source

SRC = Path(__file__).resolve().parent.parent / "src" / "testbench"
LOOP = (SRC / "evaluator_optimizer" / "loop.py").read_text(encoding="utf-8")
WORKERS = (SRC / "orchestrator_workers" / "workers.py").read_text(encoding="utf-8")


def test_produces_mutants_for_both_workloads():
    assert len(mutate_source(LOOP)) > 0
    assert len(mutate_source(WORKERS)) > 0


def test_every_mutant_is_valid_python_and_single_location():
    for source in (LOOP, WORKERS):
        for mutant in mutate_source(source):
            ast.parse(mutant.source)  # must still parse
            assert mutant.operator in {"ROR", "COR", "CRP", "AOR", "SDL"}
            assert mutant.before != mutant.after
            assert mutant.lineno > 0


def test_all_operators_fire_somewhere_across_the_workloads():
    fired = {m.operator for m in mutate_source(LOOP) + mutate_source(WORKERS)}
    # The loop has a comparison, a numeric bound, and a break; the orchestrator adds more.
    assert {"ROR", "CRP", "SDL"} <= fired


def test_key_faults_are_present_in_the_loop():
    loop_mutants = mutate_source(LOOP)
    # ROR on the score threshold check (score >= threshold -> score < threshold).
    assert any(m.operator == "ROR" and ">=" in m.before for m in loop_mutants)
    # SDL that deletes the loop's break (removes the termination condition).
    assert any(m.operator == "SDL" and m.before.strip() == "break" for m in loop_mutants)


def test_restricting_operators():
    only_ror = mutate_source(LOOP, operators="ROR")
    assert only_ror and all(m.operator == "ROR" for m in only_ror)
