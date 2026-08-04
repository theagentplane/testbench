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


# --- registry: MAST-labelled mutants ----------------------------------------------- #
def test_registry_labels_mutants_with_mast_modes():
    from testbench.mutation import MASTMode, enumerate_labeled

    labeled = enumerate_labeled(mast_only=True)
    assert labeled  # some faults map to a named MAST category
    modes = {lm.mast for lm in labeled}
    assert MASTMode.OTHER not in modes  # mast_only filters OTHER out
    assert MASTMode.TERMINATION in modes  # the loop's break / threshold faults


# --- equivalents: run a mutant and compare behaviour ------------------------------- #
def test_baseline_loop_converges():
    from testbench.mutation import loop_outcome, source_of

    score, iterations, _ = loop_outcome(source_of("evaluator_optimizer.loop"))
    assert score >= 0.8 and iterations == 3  # converges before the raised cap of 5


def test_termination_fault_is_not_equivalent():
    from testbench.mutation import enumerate_labeled, is_equivalent
    from testbench.mutation.registry import MASTMode

    termination = [
        lm
        for lm in enumerate_labeled()
        if lm.mast is MASTMode.TERMINATION and lm.mutant.operator == "SDL"
    ]
    assert termination  # deleting the break is a real, observable fault
    assert not is_equivalent(termination[0])


def test_benign_variant_is_behaviour_preserving():
    from testbench.mutation import benign_variants, loop_outcome, source_of

    src = source_of("evaluator_optimizer.loop")
    baseline = loop_outcome(src)
    variants = benign_variants(src)
    assert variants
    for variant in variants:
        assert loop_outcome(variant.source) == baseline  # a benign edit changes nothing
