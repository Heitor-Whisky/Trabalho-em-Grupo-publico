"""Indicators defined at query time, from columns the panel already has. Nothing is written: the dictionary and the run identity stay as they are, so a new ratio costs no run.

An expression is arithmetic over panel columns, parsed by ast and rebuilt as a polars expression: only names, numbers, + - * / and parentheses pass, never eval. A division by zero gives null.
pos(x) is x when positive and null otherwise: a multiple over a negative EBITDA means nothing, and the panel leaves those cells null too.
Rules that keep a derived value honest: it is known from the latest of its operands, an operand hidden by as_of gives null, a gap in an operand propagates, a result that is not finite gives null at every step, because x / inf would read as a real zero, only numeric columns enter, and the three
bases never mix: first reported, restated and single-basis (a per-row mixture of the two).
"""
import ast
import re
from dataclasses import dataclass
from typing import Optional

import polars as pl

OPERATORS = {ast.Add: lambda a, b: a + b, ast.Sub: lambda a, b: a - b, ast.Mult: lambda a, b: a * b}
NAME = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*\Z")
TEXT = re.compile(r"^[A-Za-z0-9_+\-*/(). ]+\Z")
MAX_TEXT, MAX_NODES, MAX_COST, MIN_CONSTANT, MAX_CONSTANT = 300, 150, 400, 1e-15, 1e15
BASES = {"contabil": "primeiro divulgado", "reapresentado": "reapresentado", "base_unica": "base única"}


class IndicatorError(ValueError):
    """The expression or the definition is not acceptable."""


@dataclass(frozen=True)
class Indicator:
    name: str
    expression: str
    definition: str = ""
    unit: str = ""
    version: int = 1
    group: str = ""

    @property
    def operands(self) -> tuple:
        tree = _parse(self.expression)
        functions = {id(c.func) for c in ast.walk(tree) if isinstance(c, ast.Call)}
        return tuple(sorted({n.id for n in ast.walk(tree) if isinstance(n, ast.Name) and id(n) not in functions}))

    def expr(self) -> pl.Expr:
        built = _build(_parse(self.expression))
        return pl.when(built.is_finite()).then(built).alias(self.name)


def _parse(expression: str) -> ast.AST:
    if len(expression) > MAX_TEXT or not TEXT.match(expression):
        raise IndicatorError(f"expressão inválida: só colunas, números, + - * / e parênteses, até {MAX_TEXT} caracteres: {expression[:60]}")
    try:
        tree = ast.parse(expression, mode="eval").body
    except (SyntaxError, ValueError, RecursionError, MemoryError) as e:
        raise IndicatorError(f"expressão inválida: {expression[:60]}") from e
    if sum(1 for _ in ast.walk(tree)) > MAX_NODES or _cost(tree) > MAX_COST:
        raise IndicatorError(f"expressão longa demais: {expression[:60]}")
    return tree


def _cost(node: ast.AST) -> int:
    """Size of the polars expression: pos repeats its argument and a division its denominator, so nesting doubles it. Counting the source would let a short expression exhaust the memory."""
    if isinstance(node, ast.BinOp):
        return 1 + _cost(node.left) + (2 if isinstance(node.op, ast.Div) else 1) * _cost(node.right)
    if isinstance(node, ast.Call):
        return 1 + 2 * sum(_cost(a) for a in node.args)
    if isinstance(node, ast.UnaryOp):
        return 1 + _cost(node.operand)
    return 1


def _build(node: ast.AST) -> pl.Expr:
    if isinstance(node, ast.Name):
        return pl.col(node.id).cast(pl.Float64)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
        try:
            number = float(node.value)
        except OverflowError:
            number = float("inf")
        if number != 0 and not MIN_CONSTANT <= abs(number) <= MAX_CONSTANT:
            raise IndicatorError(f"número fora do limite: {str(node.value)[:40]}")
        return pl.lit(number)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        return -_build(node.operand)
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "pos" and len(node.args) == 1 and not node.keywords:
        inner = _build(node.args[0])
        return pl.when(inner > 0).then(inner)
    if isinstance(node, ast.BinOp):
        left, right = _build(node.left), _build(node.right)
        if isinstance(node.op, ast.Div):
            return pl.when(right.abs().is_between(0.0, float("inf"), closed="none")).then(left / right)
        if type(node.op) in OPERATORS:
            return OPERATORS[type(node.op)](left, right)
    raise IndicatorError(f"só aritmética com colunas do painel: {ast.dump(node)[:80]}")


def validate(indicator: Indicator, schema, classes: dict) -> Indicator:
    """The expression parses, and every operand is a numeric panel column on a single basis."""
    indicator.expr()
    operands = indicator.operands
    if not operands:
        raise IndicatorError(f"{indicator.name}: expressão sem coluna")
    missing = [o for o in operands if o not in schema]
    if missing:
        raise IndicatorError(f"{indicator.name}: colunas fora do painel: {missing}")
    text = [o for o in operands if not schema[o].is_numeric()]
    if text:
        raise IndicatorError(f"{indicator.name}: colunas não numéricas: {text}")
    outside = [o for o in operands if classes.get(o) not in BASES]
    if outside:
        raise IndicatorError(f"{indicator.name}: colunas que não entram em indicador: {outside}")
    bases = {classes[o] for o in operands}
    if len(bases) > 1:
        raise IndicatorError(f"{indicator.name}: mistura {', '.join(sorted(BASES[b] for b in bases))}")
    return indicator


def ad_hoc(text: str) -> Optional[Indicator]:
    """An expression typed in a query, such as ``ebit_ttm / assets``; None when the text is a plain column name."""
    return None if NAME.match(text) else Indicator(text, text, "Razão livre da consulta")


REGISTRY: dict = {}


def register(indicator: Indicator) -> Indicator:
    """Adds to the catalog. A changed definition must raise the version: a published number never changes meaning silently."""
    if not NAME.match(indicator.name):
        raise IndicatorError(f"nome inválido: {indicator.name!r}")
    indicator.expr()
    if not indicator.operands:
        raise IndicatorError(f"{indicator.name}: expressão sem coluna")
    known = REGISTRY.get(indicator.name)
    if known and known != indicator and known.version >= indicator.version:
        raise IndicatorError(f"{indicator.name} já existe na versão {known.version}: suba a versão para mudar a definição")
    REGISTRY[indicator.name] = indicator
    return indicator
