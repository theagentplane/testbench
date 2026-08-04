"""Classical mutation operators over Python source, implemented on the AST.

Each operator produces one mutant per applicable location: it parses the source into an
Abstract Syntax Tree, changes a single node, and unparses back to source. The five
operators are standard in the mutation-testing literature:

- ROR  relational operator replacement  (``>=`` -> ``<``, ``==`` -> ``!=``, ...)
- COR  conditional operator replacement  (``and`` <-> ``or``)
- CRP  constant replacement              (a numeric literal ``n`` -> ``n + 1``)
- AOR  arithmetic operator replacement   (``+`` <-> ``-``, ``*`` <-> ``/``)
- SDL  statement deletion                (a statement -> ``pass``)

Pure standard library; no external imports.
"""

from __future__ import annotations

import ast
from dataclasses import dataclass


@dataclass(frozen=True)
class Mutant:
    """One mutation of a module's source."""

    operator: str  # ROR | COR | CRP | AOR | SDL
    lineno: int
    before: str  # the original node, unparsed
    after: str  # the mutated node, unparsed
    source: str  # the full mutated module source


class _Operator(ast.NodeTransformer):
    """Base: apply the mutation only at the ``target`` occurrence (0-indexed)."""

    name = ""

    def __init__(self, target: int) -> None:
        self.target = target
        self._seen = -1
        self.applied = False
        self.lineno = 0
        self.before = ""
        self.after = ""

    def _hit(self) -> bool:
        self._seen += 1
        return self._seen == self.target


class _ROR(_Operator):
    name = "ROR"
    FLIP = {
        ast.Gt: ast.LtE, ast.Lt: ast.GtE, ast.GtE: ast.Lt,
        ast.LtE: ast.Gt, ast.Eq: ast.NotEq, ast.NotEq: ast.Eq,
    }

    def visit_Compare(self, node: ast.Compare) -> ast.AST:
        self.generic_visit(node)
        if len(node.ops) == 1 and type(node.ops[0]) in self.FLIP and self._hit():
            self.before = ast.unparse(node)
            node.ops[0] = self.FLIP[type(node.ops[0])]()
            self.after = ast.unparse(node)
            self.lineno = node.lineno
            self.applied = True
        return node


class _COR(_Operator):
    name = "COR"

    def visit_BoolOp(self, node: ast.BoolOp) -> ast.AST:
        self.generic_visit(node)
        if self._hit():
            self.before = ast.unparse(node)
            node.op = ast.Or() if isinstance(node.op, ast.And) else ast.And()
            self.after = ast.unparse(node)
            self.lineno = node.lineno
            self.applied = True
        return node


class _CRP(_Operator):
    name = "CRP"

    def visit_Constant(self, node: ast.Constant) -> ast.AST:
        if isinstance(node.value, bool) or not isinstance(node.value, (int, float)):
            return node
        if self._hit():
            self.before = ast.unparse(node)
            replacement = ast.Constant(value=node.value + 1)
            self.after = ast.unparse(replacement)
            self.lineno = node.lineno
            self.applied = True
            return ast.copy_location(replacement, node)
        return node


class _AOR(_Operator):
    name = "AOR"
    FLIP = {ast.Add: ast.Sub, ast.Sub: ast.Add, ast.Mult: ast.Div, ast.Div: ast.Mult}

    def visit_BinOp(self, node: ast.BinOp) -> ast.AST:
        self.generic_visit(node)
        if type(node.op) in self.FLIP and self._hit():
            self.before = ast.unparse(node)
            node.op = self.FLIP[type(node.op)]()
            self.after = ast.unparse(node)
            self.lineno = node.lineno
            self.applied = True
        return node


class _SDL(_Operator):
    name = "SDL"

    def _maybe_delete(self, node: ast.stmt) -> ast.AST:
        if self._hit():
            self.before = ast.unparse(node)
            self.after = "pass"
            self.lineno = getattr(node, "lineno", 0)
            self.applied = True
            return ast.copy_location(ast.Pass(), node)
        return node

    def visit_Break(self, node: ast.Break) -> ast.AST:
        return self._maybe_delete(node)

    def visit_Continue(self, node: ast.Continue) -> ast.AST:
        return self._maybe_delete(node)

    def visit_Assign(self, node: ast.Assign) -> ast.AST:
        return self._maybe_delete(node)

    def visit_Expr(self, node: ast.Expr) -> ast.AST:
        return self._maybe_delete(node)

    def visit_If(self, node: ast.If) -> ast.AST:
        self.generic_visit(node)
        return self._maybe_delete(node)


_OPERATORS: tuple[type[_Operator], ...] = (_ROR, _COR, _CRP, _AOR, _SDL)


def _mutants_for(source: str, operator_cls: type[_Operator]) -> list[Mutant]:
    mutants: list[Mutant] = []
    index = 0
    while True:
        transformer = operator_cls(index)
        mutated = transformer.visit(ast.parse(source))
        if not transformer.applied:
            break
        ast.fix_missing_locations(mutated)
        mutants.append(
            Mutant(
                operator=transformer.name,
                lineno=transformer.lineno,
                before=transformer.before,
                after=transformer.after,
                source=ast.unparse(mutated),
            )
        )
        index += 1
    return mutants


def mutate_source(source: str, operators: str | None = None) -> list[Mutant]:
    """Every single-location mutant of ``source``. Restrict with e.g. ``operators="ROR,SDL"``."""
    wanted = {o.strip() for o in operators.split(",")} if operators else None
    out: list[Mutant] = []
    for operator_cls in _OPERATORS:
        if wanted is None or operator_cls.name in wanted:
            out.extend(_mutants_for(source, operator_cls))
    return out
