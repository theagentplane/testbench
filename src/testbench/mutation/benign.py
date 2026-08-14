"""Behaviour-preserving edits of a workload, the negative cases for the false-positive
rate. A test must PASS on these: they change the source but not what the agent does. A
method that fails a benign edit is over-fitting to incidental detail rather than testing
behaviour.
"""

from __future__ import annotations

import ast

from testbench.mutation.operators import Mutant


def benign_variants(source: str) -> list[Mutant]:
    """One behaviour-preserving variant per top-level function: a dead local assignment
    inserted at the top of its body."""
    tree = ast.parse(source)
    functions = [n for n in tree.body if isinstance(n, ast.FunctionDef)]
    variants: list[Mutant] = []
    for index in range(len(functions)):
        copy_tree = ast.parse(source)
        target = [n for n in copy_tree.body if isinstance(n, ast.FunctionDef)][index]
        noop = ast.Assign(
            targets=[ast.Name(id="_unused_benign", ctx=ast.Store())],
            value=ast.Constant(value=None),
        )
        target.body.insert(0, noop)
        ast.fix_missing_locations(copy_tree)
        variants.append(
            Mutant(
                operator="BENIGN",
                lineno=target.lineno,
                before=target.name,
                after=f"{target.name}: +dead local",
                source=ast.unparse(copy_tree),
            )
        )
    return variants
