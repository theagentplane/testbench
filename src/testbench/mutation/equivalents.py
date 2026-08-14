"""Run a mutant and decide whether it changes observable behaviour.

A mutant that produces the same outcome as the original is *equivalent*: no test could
catch it, so counting it would understate detection. We run the mutant with the offline,
deterministic stub client (no external tool, no network) and compare its outcome against
the baseline. Loop mutants are run here; orchestrator mutants are run by the tool-side
harness that wires them into the graph.
"""

from __future__ import annotations

import types

from testbench.core import RunConfig, make_client
from testbench.mutation.registry import LabeledMutant, source_of

# Convergence with the stub happens at iteration 3, so a larger cap makes a removed
# termination condition observable (the loop then runs to the cap instead of stopping).
_LOOP_CFG = RunConfig(max_iters=5)
_LOOP_TASK = "Explain token governance to a new engineer in two sentences."


def load_module(qualname: str, package: str, source: str) -> types.ModuleType:
    """Exec mutated ``source`` as a module so its relative imports resolve."""
    module = types.ModuleType(qualname)
    module.__package__ = package
    module.__name__ = qualname
    module.__file__ = f"<mutant:{qualname}>"
    exec(compile(source, module.__file__, "exec"), module.__dict__)  # noqa: S102
    return module


def loop_outcome(source: str) -> tuple[float, int, str]:
    """Observable outcome of the generator-evaluator loop: (score, iterations, answer)."""
    module = load_module(
        "testbench.evaluator_optimizer.loop", "testbench.evaluator_optimizer", source
    )
    result = module.refine(_LOOP_TASK, make_client(_LOOP_CFG), None, _LOOP_CFG)
    return (round(result.score, 4), result.iterations, result.answer)


def is_equivalent(labeled: LabeledMutant) -> bool:
    """True if the mutant is observably identical to the original (should be dropped)."""
    if not labeled.module.endswith("loop"):
        return False  # orchestrator equivalence is decided by the tool-side harness
    baseline = loop_outcome(source_of(labeled.module))
    try:
        mutated = loop_outcome(labeled.mutant.source)
    except Exception:
        return False  # a mutant that errors is observably different (and catchable)
    return mutated == baseline


def drop_equivalents(mutants: list[LabeledMutant]) -> list[LabeledMutant]:
    """Return only the non-equivalent (catchable) mutants."""
    return [m for m in mutants if not is_equivalent(m)]
