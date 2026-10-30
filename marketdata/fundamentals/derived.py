"""Indicators defined at query time, from columns the panel already has. Nothing is written: the dictionary and the run identity stay as they are, so a new ratio costs no run.

An expression is arithmetic over panel columns, parsed by ast and rebuilt as a polars expression: only names, numbers, + - * / and parentheses pass, never eval. A division by zero gives null.
pos(x) is x when positive and null otherwise: a multiple over a negative EBITDA means nothing, and the panel leaves those cells null too.
Rules that keep a derived value honest: it is known from the latest of its operands, an operand hidden by as_of gives null, a gap in an operand propagates, and point-in-time and restated
operands do not mix.
"""
import ast
import re
from dataclasses import dataclass
from typing import Optional

import polars as pl

OPERATORS = {ast.Add: lambda a, b: a + b, ast.Sub: lambda a, b: a - b, ast.Mult: lambda a, b: a * b}
NAME = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


class IndicatorError(ValueError):
    """The expression or the definition is not acceptable."""


@dataclass(frozen=True)
class Indicator:
    name: str
    expression: str
    definition: str = ""
    unit: str = ""
    version: int = 1

    @property
    def operands(self) -> tuple:
        tree = _parse(self.expression)
        functions = {id(c.func) for c in ast.walk(tree) if isinstance(c, ast.Call)}
        return tuple(sorted({n.id for n in ast.walk(tree) if isinstance(n, ast.Name) and id(n) not in functions}))

    def expr(self) -> pl.Expr:
        return _build(_parse(self.expression)).alias(self.name)


def _parse(expression: str) -> ast.AST:
    try:
        return ast.parse(expression, mode="eval").body
    except SyntaxError as e:
        raise IndicatorError(f"expressão inválida: {expression}") from e


def _build(node: ast.AST) -> pl.Expr:
    if isinstance(node, ast.Name):
        return pl.col(node.id).cast(pl.Float64)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
        return pl.lit(float(node.value))
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        return -_build(node.operand)
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "pos" and len(node.args) == 1 and not node.keywords:
        inner = _build(node.args[0])
        return pl.when(inner > 0).then(inner)
    if isinstance(node, ast.BinOp):
        left, right = _build(node.left), _build(node.right)
        if isinstance(node.op, ast.Div):
            return pl.when(right != 0).then(left / right)
        if type(node.op) in OPERATORS:
            return OPERATORS[type(node.op)](left, right)
    raise IndicatorError(f"só aritmética com colunas do painel: {ast.dump(node)[:80]}")


def validate(indicator: Indicator, columns) -> Indicator:
    indicator.expr()
    operands = indicator.operands
    if not operands:
        raise IndicatorError(f"{indicator.name}: expressão sem coluna")
    missing = [o for o in operands if o not in columns]
    if missing:
        raise IndicatorError(f"{indicator.name}: colunas fora do painel: {missing}")
    if len({"restated" in o or "single_basis" in o for o in operands}) > 1:
        raise IndicatorError(f"{indicator.name}: mistura colunas do primeiro divulgado e reapresentadas")
    return indicator


def ad_hoc(text: str) -> Optional[Indicator]:
    """An expression typed in a query, such as ``ebit_ttm / assets``; None when the text is a plain column name."""
    return None if NAME.match(text) else Indicator(text, text, "Razão livre da consulta")


REGISTRY: dict = {}


def register(indicator: Indicator) -> Indicator:
    """Adds to the catalog. A changed definition must raise the version: a published number never changes meaning silently."""
    known = REGISTRY.get(indicator.name)
    if known and known != indicator and known.version >= indicator.version:
        raise IndicatorError(f"{indicator.name} já existe na versão {known.version}: suba a versão para mudar a definição")
    REGISTRY[indicator.name] = indicator
    return indicator
