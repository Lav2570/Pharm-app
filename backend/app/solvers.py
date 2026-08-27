"""Numerical integration solvers matching Berkeley Madonna methods."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

import numpy as np

from .model import CompiledModel


DerivFn = Callable[[dict[str, float], float, float], dict[str, float]]
StateFn = Callable[[dict[str, float], float, float], None]


@dataclass
class SimulationResult:
  time: list[float] = field(default_factory=list)
  variables: dict[str, list[float]] = field(default_factory=dict)
  method: str = "RK4"
  messages: list[str] = field(default_factory=list)


def simulate(model: CompiledModel, method: str | None = None) -> SimulationResult:
  method = method or model.parsed.method or "RK4"
  params = model.parameters
  t0 = params["STARTTIME"]
  t1 = params["STOPTIME"]
  dt = params["DT"]
  dtout = params.get("DTOUT", 0.0)

  states = model.initialize_states()
  result = SimulationResult(method=method)
  result.variables = {name: [] for name in _output_names(model)}

  def record(t: float, s: dict[str, float]) -> None:
    model._evaluate_algebraic(s, t, dt)
    result.time.append(t)
    for name in result.variables:
      result.variables[name].append(s.get(name, 0.0))

  record(t0, dict(states))
  last_out = t0
  out_interval = dtout if dtout > 0 else 0.0

  if method == "Euler":
    t = t0
    while t < t1 - 1e-15:
      h = min(dt, t1 - t)
      _step_fixed(model, states, t, h, _euler_step)
      model.advance_difference(states, t, h)
      t += h
      if out_interval == 0 or t - last_out >= out_interval - 1e-12:
        record(t, dict(states))
        last_out = t
  elif method == "RK2":
    t = t0
    while t < t1 - 1e-15:
      h = min(dt, t1 - t)
      _step_fixed(model, states, t, h, _rk2_step)
      model.advance_difference(states, t, h)
      t += h
      if out_interval == 0 or t - last_out >= out_interval - 1e-12:
        record(t, dict(states))
        last_out = t
  elif method == "RK4":
    t = t0
    while t < t1 - 1e-15:
      h = min(dt, t1 - t)
      _step_fixed(model, states, t, h, _rk4_step)
      model.advance_difference(states, t, h)
      t += h
      if out_interval == 0 or t - last_out >= out_interval - 1e-12:
        record(t, dict(states))
        last_out = t
  elif method == "Auto":
    _simulate_adaptive(model, states, t0, t1, params, result, stiff=False)
  elif method == "Stiff":
    _simulate_adaptive(model, states, t0, t1, params, result, stiff=True)
  else:
    raise ValueError(f"Unknown method: {method}")

  return result


def _output_names(model: CompiledModel) -> list[str]:
  if model.parsed.display_names:
    return list(model.parsed.display_names)
  names = list(model.state_names)
  names.extend(n for n in model.algebraic_order if n not in names)
  return names


def _step_fixed(
  model: CompiledModel,
  states: dict[str, float],
  t: float,
  h: float,
  stepper: Callable[[CompiledModel, dict[str, float], float, float], None],
) -> None:
  stepper(model, states, t, h)
  model._apply_limits(states, t + h, h)


def _euler_step(model: CompiledModel, states: dict[str, float], t: float, h: float) -> None:
  derivs = model.compute_derivatives(states, t, h)
  for name, d in derivs.items():
    states[name] = states.get(name, 0.0) + h * d


def _rk2_step(model: CompiledModel, states: dict[str, float], t: float, h: float) -> None:
  k1 = model.compute_derivatives(states, t, h)
  s2 = dict(states)
  for name, d in k1.items():
    s2[name] = states.get(name, 0.0) + h * d
  k2 = model.compute_derivatives(s2, t + h, h)
  for name in k1:
    states[name] = states.get(name, 0.0) + 0.5 * h * (k1[name] + k2[name])


def _rk4_step(model: CompiledModel, states: dict[str, float], t: float, h: float) -> None:
  k1 = model.compute_derivatives(states, t, h)
  s2 = _advance(states, k1, 0.5 * h)
  k2 = model.compute_derivatives(s2, t + 0.5 * h, h)
  s3 = _advance(states, k2, 0.5 * h)
  k3 = model.compute_derivatives(s3, t + 0.5 * h, h)
  s4 = _advance(states, k3, h)
  k4 = model.compute_derivatives(s4, t + h, h)
  for name in k1:
    states[name] = states.get(name, 0.0) + (h / 6.0) * (
      k1[name] + 2 * k2[name] + 2 * k3[name] + k4[name]
    )


def _advance(states: dict[str, float], derivs: dict[str, float], h: float) -> dict[str, float]:
  out = dict(states)
  for name, d in derivs.items():
    out[name] = states.get(name, 0.0) + h * d
  return out


def _simulate_adaptive(
  model: CompiledModel,
  states: dict[str, float],
  t0: float,
  t1: float,
  params: dict[str, float],
  result: SimulationResult,
  stiff: bool,
) -> None:
  """Adaptive integration using Cash-Karp (Auto) or Rosenbrock (Stiff) methods."""
  dtmin = params["DTMIN"]
  dtmax = params["DTMAX"]
  tol = params["TOLERANCE"]
  dtout = params.get("DTOUT", 0.0)
  h = dtmin
  t = t0
  last_out = t0

  def record(t_val: float) -> None:
    model._evaluate_algebraic(states, t_val, h)
    result.time.append(t_val)
    for name in result.variables:
      result.variables[name].append(states.get(name, 0.0))

  while t < t1 - 1e-15:
    h = min(h, t1 - t)
    if stiff:
      accepted, err_max, y_new = _rosenbrock_step(model, states, t, h)
    else:
      accepted, err_max, y_new = _rk45_step(model, states, t, h)

    if not accepted:
      h = max(dtmin, h * 0.5)
      continue

    states.update(y_new)
    model._apply_limits(states, t + h, h)
    model.advance_difference(states, t, h)
    t += h

    if dtout == 0 or t - last_out >= dtout - 1e-12:
      record(t)
      last_out = t

    if err_max > 0:
      power = 0.25 if stiff else 0.2
      factor = 0.99 * (tol / err_max) ** power
      factor = max(0.5 if stiff else 0.1, min(2.0 if stiff else 10.0, factor))
      if err_max < tol:
        h = min(dtmax, h * factor)
      else:
        h = max(dtmin, h * factor)
    else:
      h = min(dtmax, h * 1.5)


# Cash-Karp embedded RK45 coefficients (Numerical Recipes rkqs style)
_A2, _A3, _A4, _A5, _A6 = 0.2, 0.3, 0.6, 1.0, 0.875
_B21 = 0.2
_B31, _B32 = 0.075, 0.225
_B41, _B42, _B43 = 0.3, -0.9, 1.2
_B51, _B52, _B53, _B54 = -11 / 54, 2.5, -70 / 27, 35 / 27
_B61, _B62, _B63, _B64, _B65 = 1631 / 55296, 175 / 9216, 575 / 13824, 44275 / 110592, 253 / 4096
_C1, _C3, _C4, _C6 = 37 / 378, 250 / 621, 125 / 594, 512 / 1771
_DC1, _DC3, _DC4, _DC5, _DC6 = (
  37 / 378 - 2825 / 27648,
  250 / 621 - 18575 / 48204,
  125 / 594 - 13525 / 55296,
  -277 / 14336,
  512 / 1771 - 0.25,
)


def _rk45_step(
  model: CompiledModel, states: dict[str, float], t: float, h: float
) -> tuple[bool, float, dict[str, float]]:
  names = model.ode_states
  if not names:
    return True, 0.0, dict(states)

  y0 = {n: states.get(n, 0.0) for n in names}
  k1 = model.compute_derivatives(states, t, h)
  s2 = _advance(states, k1, _A2 * h)
  k2 = model.compute_derivatives(s2, t + _A2 * h, h)
  s3 = _advance(states, {n: _B21 * k1[n] + _B32 * k2[n] for n in names}, _A3 * h)
  k3 = model.compute_derivatives(s3, t + _A3 * h, h)
  s4 = _advance(
    states,
    {n: _B41 * k1[n] + _B42 * k2[n] + _B43 * k3[n] for n in names},
    _A4 * h,
  )
  k4 = model.compute_derivatives(s4, t + _A4 * h, h)
  s5 = _advance(
    states,
    {n: _B51 * k1[n] + _B52 * k2[n] + _B53 * k3[n] + _B54 * k4[n] for n in names},
    _A5 * h,
  )
  k5 = model.compute_derivatives(s5, t + _A5 * h, h)
  s6 = _advance(
    states,
    {
      n: _B61 * k1[n] + _B62 * k2[n] + _B63 * k3[n] + _B64 * k4[n] + _B65 * k5[n]
      for n in names
    },
    _A6 * h,
  )
  k6 = model.compute_derivatives(s6, t + _A6 * h, h)

  y_new = {}
  err_max = 0.0
  for n in names:
    y5 = y0[n] + h * (_C1 * k1[n] + _C3 * k3[n] + _C4 * k4[n] + _C6 * k6[n])
    y4 = y0[n] + h * (
      (_C1 + _DC1) * k1[n]
      + (_C3 + _DC3) * k3[n]
      + (_C4 + _DC4) * k4[n]
      + _DC5 * k5[n]
      + (_C6 + _DC6) * k6[n]
    )
    y_new[n] = y5
    scale = max(abs(y0[n]), abs(y5), 1.0)
    err = abs(y5 - y4) / scale
    err_max = max(err_max, err)

  return err_max <= model.parameters["TOLERANCE"], err_max, y_new


def _rosenbrock_step(
  model: CompiledModel, states: dict[str, float], t: float, h: float
) -> tuple[bool, float, dict[str, float]]:
  """Simplified Rosenbrock (stiff) step with numerical Jacobian."""
  names = model.ode_states
  if not names:
    return True, 0.0, dict(states)

  n = len(names)
  y0 = np.array([states.get(nm, 0.0) for nm in names])
  f0 = np.array([model.compute_derivatives(states, t, h).get(nm, 0.0) for nm in names])

  eps = 1e-8
  J = np.zeros((n, n))
  for j, nm in enumerate(names):
    perturbed = dict(states)
    delta = eps * max(abs(y0[j]), 1.0)
    perturbed[nm] = y0[j] + delta
    fp = model.compute_derivatives(perturbed, t, h)
    for i, ni in enumerate(names):
      J[i, j] = (fp.get(ni, 0.0) - f0[i]) / delta

  # Rosenbrock: (I - gamma*h*J) dy = h*f0, gamma = 1/sqrt(2)
  gamma = 0.7071067811865476
  A = np.eye(n) - gamma * h * J
  try:
    dy = np.linalg.solve(A, h * f0)
  except np.linalg.LinAlgError:
    return False, float("inf"), dict(states)

  y1 = y0 + dy
  states1 = dict(states)
  for i, nm in enumerate(names):
    states1[nm] = y1[i]
  f1 = np.array([model.compute_derivatives(states1, t + h, h).get(nm, 0.0) for nm in names])

  err_vec = np.abs(dy - 0.5 * h * (f0 + f1))
  scale = np.maximum(np.maximum(np.abs(y0), np.abs(y1)), 1.0)
  err_max = float(np.max(err_vec / scale))

  y_new = {nm: float(y1[i]) for i, nm in enumerate(names)}
  return err_max <= model.parameters["TOLERANCE"], err_max, y_new
