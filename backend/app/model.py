"""Compiled simulation model from parsed equations."""

from __future__ import annotations

from dataclasses import dataclass, field

from .evaluator import EvalContext, EvalError, ExpressionEvaluator
from .parser import ParsedModel, merge_parameter_overrides


@dataclass
class CompiledModel:
  parsed: ParsedModel
  parameters: dict[str, float]
  state_names: list[str]
  ode_states: list[str]
  diff_states: list[str]
  algebraic_order: list[str]
  evaluator: ExpressionEvaluator = field(default_factory=ExpressionEvaluator)

  @classmethod
  def from_text(cls, text: str, overrides: dict[str, float] | None = None) -> CompiledModel:
    from .parser import parse_equations

    parsed = parse_equations(text)
    params = merge_parameter_overrides(parsed, overrides or {})

    ode_states = sorted(parsed.derivatives.keys())
    diff_states = sorted(parsed.next_equations.keys())
    state_names = sorted(set(parsed.inits) | set(ode_states) | set(diff_states))

    algebraic = list(parsed.formulas.keys())
    algebraic_order = _topological_sort(algebraic, parsed.formulas, state_names)

    return cls(
      parsed=parsed,
      parameters=params,
      state_names=state_names,
      ode_states=ode_states,
      diff_states=diff_states,
      algebraic_order=algebraic_order,
    )

  def make_context(self, states: dict[str, float], time: float, dt: float) -> EvalContext:
    ctx = EvalContext(
      variables=dict(states),
      parameters=dict(self.parameters),
      time=time,
      dt=dt,
      stepsize=dt,
    )
    return ctx

  def initialize_states(self) -> dict[str, float]:
    states: dict[str, float] = {}
    for name in self.state_names:
      init_expr = self.parsed.inits.get(name, "0")
      ctx = self.make_context(states, self.parameters.get("STARTTIME", 0.0), self.parameters.get("DT", 0.02))
      states[name] = self.evaluator.evaluate(init_expr, ctx)
    self._evaluate_algebraic(states, self.parameters.get("STARTTIME", 0.0), self.parameters.get("DT", 0.02))
    self._apply_limits(states, self.parameters.get("STARTTIME", 0.0), self.parameters.get("DT", 0.02))
    return states

  def _evaluate_algebraic(self, states: dict[str, float], time: float, dt: float) -> None:
    ctx = self.make_context(states, time, dt)
    for name in self.algebraic_order:
      if name in self.parsed.formulas:
        states[name] = self.evaluator.evaluate(self.parsed.formulas[name], ctx)
        ctx.variables[name] = states[name]

  def _apply_limits(self, states: dict[str, float], time: float, dt: float) -> None:
    ctx = self.make_context(states, time, dt)
    for var, op, expr in self.parsed.limits:
      bound = self.evaluator.evaluate(expr, ctx)
      val = states.get(var, ctx.get(var))
      if op == ">=" and val < bound:
        states[var] = bound
      elif op == ">" and val <= bound:
        states[var] = bound + 1e-15
      elif op == "<=" and val > bound:
        states[var] = bound
      elif op == "<" and val >= bound:
        states[var] = bound - 1e-15

  def compute_derivatives(self, states: dict[str, float], time: float, dt: float) -> dict[str, float]:
    self._evaluate_algebraic(states, time, dt)
    ctx = self.make_context(states, time, dt)
    derivs: dict[str, float] = {}
    for name in self.ode_states:
      derivs[name] = self.evaluator.evaluate(self.parsed.derivatives[name], ctx)
    return derivs

  def advance_difference(self, states: dict[str, float], time: float, dt: float) -> None:
    self._evaluate_algebraic(states, time, dt)
    ctx = self.make_context(states, time, dt)
    updates: dict[str, float] = {}
    for name in self.diff_states:
      updates[name] = self.evaluator.evaluate(self.parsed.next_equations[name], ctx)
    states.update(updates)
    self._apply_limits(states, time + dt, dt)

  def netflow(self, state: str, deriv: float, dt: float) -> float:
    return deriv * dt


def _topological_sort(
  names: list[str], formulas: dict[str, str], state_names: list[str]
) -> list[str]:
  """Simple dependency ordering for algebraic variables."""
  if not names:
    return []
  deps: dict[str, set[str]] = {}
  all_known = set(names) | set(state_names) | {"TIME", "DT", "STEPSIZE", "PI"}
  for name in names:
    expr = formulas[name]
    tokens = set(_identifier_tokens(expr))
    deps[name] = {t for t in tokens if t in names and t != name}

  ordered: list[str] = []
  remaining = set(names)
  while remaining:
    ready = [n for n in remaining if not (deps[n] - set(ordered) - all_known)]
    if not ready:
      ordered.extend(sorted(remaining))
      break
    ready.sort()
    ordered.extend(ready)
    remaining -= set(ready)
  return ordered


def _identifier_tokens(expr: str) -> list[str]:
  import re

  return re.findall(r"[A-Za-z_][A-Za-z0-9_']*", expr)
