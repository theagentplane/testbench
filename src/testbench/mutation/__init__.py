"""AST mutation engine for the neutral benchmark.

Classical mutation operators applied to the tool-agnostic workloads, so faults are
injected at real locations rather than hand-written. This package imports nothing from
any external tool (tokenops, chronicle); the CI guard in tests/test_agnostic.py enforces
that. A tool's benchmark harness consumes the mutants from outside (see
integrations/chronicle/).
"""

from testbench.mutation.benign import benign_variants
from testbench.mutation.equivalents import drop_equivalents, is_equivalent, loop_outcome
from testbench.mutation.operators import Mutant, mutate_source
from testbench.mutation.registry import LabeledMutant, MASTMode, enumerate_labeled, source_of

__all__ = [
    "LabeledMutant",
    "MASTMode",
    "Mutant",
    "benign_variants",
    "drop_equivalents",
    "enumerate_labeled",
    "is_equivalent",
    "loop_outcome",
    "mutate_source",
    "source_of",
]
