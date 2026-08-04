"""AST mutation engine for the neutral benchmark.

Classical mutation operators applied to the tool-agnostic workloads, so faults are
injected at real locations rather than hand-written. This package imports nothing from
any external tool (tokenops, chronicle); the CI guard in tests/test_agnostic.py enforces
that. A tool's benchmark harness consumes the mutants from outside (see
integrations/chronicle/).
"""

from testbench.mutation.operators import Mutant, mutate_source

__all__ = ["Mutant", "mutate_source"]
