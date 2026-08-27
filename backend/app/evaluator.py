"""Expression evaluator for Berkeley Madonna formulas."""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from typing import Any, Callable


class EvalError(Exception):
  pass


@dataclass
class EvalContext:
  variables: dict[str, float] = field(default_factory=dict)
  parameters: dict[str, float] = field(default_factory=dict)
  time: float = 0.0
  dt: float = 0.02
  stepsize: float = 0.02
  random_seed: int = 0
  _rng_state: int = field(default=0, repr=False)

  def copy(self) -> EvalContext:
    return EvalContext(
      variables=dict(self.variables),
      parameters=dict(self.parameters),
      time=self.time,
      dt=self.dt,
      stepsize=self.stepsize,
      random_seed=self.random_seed,
      _rng_state=self._rng_state,
    )

  def get(self, name: str) -> float:
    upper = name.upper()
    if upper == "TIME":
      return self.time
    if upper == "DT":
      return self.dt
    if upper == "STEPSIZE":
      return self.stepsize
    if upper == "PI":
      return math.pi
    if name in self.variables:
      return self.variables[name]
    if upper in self.parameters:
      return self.parameters[upper]
    if name in self.parameters:
      return self.parameters[name]
    raise EvalError(f"Unknown variable: {name}")


def _lcg(seed: int) -> tuple[float, int]:
  seed = (seed * 1664525 + 1013904223) & 0xFFFFFFFF
  return seed / 0xFFFFFFFF, seed


class ExpressionEvaluator:
  def __init__(self) -> None:
    self._cache: dict[str, Any] = {}

  def evaluate(self, expr: str, ctx: EvalContext) -> float:
    expr = expr.strip()
    if not expr:
      raise EvalError("Empty expression")
    return float(self._eval(expr, ctx))

  def _eval(self, expr: str, ctx: EvalContext) -> Any:
    expr = expr.strip()
    tokens = self._tokenize(expr)
    result, pos = self._parse_expr(tokens, 0, ctx)
    if pos < len(tokens):
      raise EvalError(f"Unexpected token: {tokens[pos]}")
    return result

  def _tokenize(self, expr: str) -> list[str]:
    pattern = (
      r"\s+|"
      r"(<=|>=|<>|==|!=|\*\*|"
      r"[+\-*/^(),=<>]|"
      r"\d+\.\d+|\d+\.|\.\d+|\d+|"
      r"[A-Za-z_][A-Za-z0-9_']*)"
    )
    tokens = [t for t in re.findall(pattern, expr) if t.strip()]
    return tokens

  def _parse_expr(self, tokens: list[str], pos: int, ctx: EvalContext) -> tuple[Any, int]:
    return self._parse_or(tokens, pos, ctx)

  def _parse_or(self, tokens: list[str], pos: int, ctx: EvalContext) -> tuple[Any, int]:
    left, pos = self._parse_and(tokens, pos, ctx)
    while pos < len(tokens) and tokens[pos].upper() == "OR":
      right, pos = self._parse_and(tokens, pos + 1, ctx)
      left = 1.0 if (left and right) else 0.0
    return left, pos

  def _parse_and(self, tokens: list[str], pos: int, ctx: EvalContext) -> tuple[Any, int]:
    left, pos = self._parse_not(tokens, pos, ctx)
    while pos < len(tokens) and tokens[pos].upper() == "AND":
      right, pos = self._parse_not(tokens, pos + 1, ctx)
      left = 1.0 if (left and right) else 0.0
    return left, pos

  def _parse_not(self, tokens: list[str], pos: int, ctx: EvalContext) -> tuple[Any, int]:
    if pos < len(tokens) and tokens[pos].upper() == "NOT":
      val, pos = self._parse_not(tokens, pos + 1, ctx)
      return (0.0 if val else 1.0), pos
    return self._parse_comparison(tokens, pos, ctx)

  def _parse_comparison(self, tokens: list[str], pos: int, ctx: EvalContext) -> tuple[Any, int]:
    left, pos = self._parse_additive(tokens, pos, ctx)
    while pos < len(tokens) and tokens[pos] in ("=", "==", "<>", "!=", "<", "<=", ">", ">="):
      op = tokens[pos]
      right, pos = self._parse_additive(tokens, pos + 1, ctx)
      if op in ("=", "=="):
        left = 1.0 if left == right else 0.0
      elif op in ("<>", "!="):
        left = 1.0 if left != right else 0.0
      elif op == "<":
        left = 1.0 if left < right else 0.0
      elif op == "<=":
        left = 1.0 if left <= right else 0.0
      elif op == ">":
        left = 1.0 if left > right else 0.0
      elif op == ">=":
        left = 1.0 if left >= right else 0.0
    return left, pos

  def _parse_additive(self, tokens: list[str], pos: int, ctx: EvalContext) -> tuple[Any, int]:
    left, pos = self._parse_multiplicative(tokens, pos, ctx)
    while pos < len(tokens) and tokens[pos] in ("+", "-"):
      op = tokens[pos]
      right, pos = self._parse_multiplicative(tokens, pos + 1, ctx)
      left = left + right if op == "+" else left - right
    return left, pos

  def _parse_multiplicative(self, tokens: list[str], pos: int, ctx: EvalContext) -> tuple[Any, int]:
    left, pos = self._parse_power(tokens, pos, ctx)
    while pos < len(tokens) and tokens[pos] in ("*", "/"):
      op = tokens[pos]
      right, pos = self._parse_power(tokens, pos + 1, ctx)
      if op == "*":
        left = left * right
      else:
        if right == 0:
          raise EvalError("Division by zero")
        left = left / right
    return left, pos

  def _parse_power(self, tokens: list[str], pos: int, ctx: EvalContext) -> tuple[Any, int]:
    left, pos = self._parse_unary(tokens, pos, ctx)
    if pos < len(tokens) and tokens[pos] in ("^", "**"):
      right, pos = self._parse_power(tokens, pos + 1, ctx)
      left = left ** right
    return left, pos

  def _parse_unary(self, tokens: list[str], pos: int, ctx: EvalContext) -> tuple[Any, int]:
    if pos < len(tokens) and tokens[pos] == "-":
      val, pos = self._parse_unary(tokens, pos + 1, ctx)
      return -val, pos
    if pos < len(tokens) and tokens[pos] == "+":
      return self._parse_unary(tokens, pos + 1, ctx)
    return self._parse_primary(tokens, pos, ctx)

  def _parse_primary(self, tokens: list[str], pos: int, ctx: EvalContext) -> tuple[Any, int]:
    if pos >= len(tokens):
      raise EvalError("Unexpected end of expression")

    tok = tokens[pos]

    if tok.upper() == "IF":
      return self._parse_if(tokens, pos, ctx)

    if re.match(r"^\d", tok) or tok.startswith("."):
      return float(tok), pos + 1

    if tok == "(":
      val, pos = self._parse_expr(tokens, pos + 1, ctx)
      if pos >= len(tokens) or tokens[pos] != ")":
        raise EvalError("Expected ')'")
      return val, pos + 1

    if re.match(r"^[A-Za-z_]", tok):
      if pos + 1 < len(tokens) and tokens[pos + 1] == "(":
        return self._parse_function(tok, tokens, pos, ctx)
      return ctx.get(tok), pos + 1

    raise EvalError(f"Unexpected token: {tok}")

  def _parse_if(self, tokens: list[str], pos: int, ctx: EvalContext) -> tuple[Any, int]:
    pos += 1
    cond, pos = self._parse_expr(tokens, pos, ctx)
    if pos >= len(tokens) or tokens[pos].upper() != "THEN":
      raise EvalError("Expected THEN in IF expression")
    pos += 1
    true_val, pos = self._parse_expr(tokens, pos, ctx)
    if pos >= len(tokens) or tokens[pos].upper() != "ELSE":
      raise EvalError("Expected ELSE in IF expression")
    pos += 1
    false_val, pos = self._parse_expr(tokens, pos, ctx)
    return (true_val if cond else false_val), pos

  def _parse_function(
    self, name: str, tokens: list[str], pos: int, ctx: EvalContext
  ) -> tuple[Any, int]:
    pos += 2  # skip name and '('
    args: list[float] = []
    if pos < len(tokens) and tokens[pos] != ")":
      while True:
        val, pos = self._parse_expr(tokens, pos, ctx)
        args.append(float(val))
        if pos < len(tokens) and tokens[pos] == ",":
          pos += 1
          continue
        break
    if pos >= len(tokens) or tokens[pos] != ")":
      raise EvalError(f"Expected ')' after function {name}")
    pos += 1
    return self._call_function(name.upper(), args, ctx), pos

  def _call_function(self, name: str, args: list[float], ctx: EvalContext) -> float:
    unary = {
      "ABS": abs,
      "SQRT": math.sqrt,
      "INT": math.floor,
      "ROUND": round,
      "SIN": math.sin,
      "COS": math.cos,
      "TAN": math.tan,
      "ARCSIN": math.asin,
      "ARCCOS": math.acos,
      "ARCTAN": math.atan,
      "SINH": math.sinh,
      "COSH": math.cosh,
      "TANH": math.tanh,
      "LOGN": math.log,
      "LOG10": math.log10,
      "EXP": math.exp,
      "ERF": math.erf,
      "ERFC": math.erfc,
    }
    if name in unary and len(args) == 1:
      return float(unary[name](args[0]))

    if name == "MOD" and len(args) == 2:
      return float(args[0] % args[1])
    if name == "MIN":
      return float(min(args))
    if name == "MAX":
      return float(max(args))
    if name == "SUM":
      return float(sum(args))
    if name == "MEAN":
      return float(sum(args) / len(args)) if args else 0.0
    if name == "SWITCH" and len(args) == 2:
      return 1.0 if args[0] >= args[1] else 0.0
    if name == "STEP" and len(args) == 2:
      return args[0] if ctx.time >= args[1] else 0.0
    if name == "PULSE" and len(args) >= 2:
      v, first = args[0], args[1]
      repeat = args[2] if len(args) > 2 else 0.0
      if ctx.time < first:
        return 0.0
      if repeat <= 0:
        return v if abs(ctx.time - first) < ctx.dt else 0.0
      phase = (ctx.time - first) % repeat
      return v if phase < ctx.dt else 0.0
    if name == "SQUAREPULSE" and len(args) == 2:
      t0, duration = args
      return 1.0 if t0 <= ctx.time < t0 + duration else 0.0
    if name == "RANDOM":
      lo = args[0] if args else 0.0
      hi = args[1] if len(args) > 1 else 1.0
      if len(args) > 2:
        ctx._rng_state = int(args[2]) & 0xFFFFFFFF
      val, ctx._rng_state = _lcg(ctx._rng_state or ctx.random_seed)
      return lo + val * (hi - lo)
    if name == "NORMAL" and len(args) >= 2:
      mu, sd = args[0], args[1]
      u1, ctx._rng_state = _lcg(ctx._rng_state or ctx.random_seed)
      u2, ctx._rng_state = _lcg(ctx._rng_state)
      z = math.sqrt(-2 * math.log(max(u1, 1e-12))) * math.cos(2 * math.pi * u2)
      return mu + sd * z

    raise EvalError(f"Unknown or invalid function: {name}")
