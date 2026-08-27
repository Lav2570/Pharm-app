"""Lexer and parser for Berkeley Madonna equation syntax."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any


@dataclass
class ParsedModel:
    method: str = "RK4"
    parameters: dict[str, float] = field(default_factory=dict)
    inits: dict[str, str] = field(default_factory=dict)
    derivatives: dict[str, str] = field(default_factory=dict)
    formulas: dict[str, str] = field(default_factory=dict)
    next_equations: dict[str, str] = field(default_factory=dict)
    limits: list[tuple[str, str, str]] = field(default_factory=list)
    display_names: list[str] | None = None
    renames: dict[str, str] = field(default_factory=dict)
    messages: list[str] = field(default_factory=list)

    @property
    def state_names(self) -> list[str]:
        names = set(self.inits)
        names.update(self.derivatives)
        names.update(self.next_equations)
        return sorted(names)

    @property
    def algebraic_names(self) -> list[str]:
        states = set(self.state_names)
        return sorted(n for n in self.formulas if n not in states)


def _strip_comments(text: str) -> str:
  """Remove BM-style comments while preserving string structure."""
  result: list[str] = []
  i = 0
  n = len(text)
  while i < n:
    if text[i] == "{":
      depth = 1
      i += 1
      while i < n and depth > 0:
        if text[i] == "{":
          depth += 1
        elif text[i] == "}":
          depth -= 1
        i += 1
      continue
    if text[i] == ";":
      while i < n and text[i] != "\n":
        i += 1
      continue
    result.append(text[i])
    i += 1
  return "".join(result)


def _normalize_equation_line(line: str) -> str:
  line = line.strip()
  if not line:
    return ""
  # Allow multiple equations per line separated by semicolons (outside comments already stripped)
  return line


def _split_statements(text: str) -> list[str]:
  text = _strip_comments(text)
  # Split on newlines and semicolons for multiple statements per line
  statements: list[str] = []
  for raw_line in text.splitlines():
    line = raw_line.strip()
    if not line:
      continue
    for part in line.split(";"):
      part = part.strip()
      if part:
        statements.append(part)
  return statements


def _parse_prime_derivative(stmt: str) -> tuple[str, str] | None:
  """Parse x' = expr, x'' = expr, etc."""
  m = re.match(r"^([A-Za-z_][A-Za-z0-9_']*)'\s*=\s*(.+)$", stmt, re.IGNORECASE)
  if not m:
    return None
  var = m.group(1)
  order = var.count("'")
  base = var.replace("'", "")
  expr = m.group(2).strip()
  return _expand_prime_equation(base, order, expr)


def _expand_prime_equation(base: str, order: int, expr: str) -> tuple[str, str]:
  """Convert higher-order prime notation to first-order derivative on highest derivative state."""
  if order == 0:
    return base, expr
  # x'' = f  =>  state is x', derivative d/dt(x') = f
  # We store derivative keyed by the state variable name
  state_name = base + "'" * order
  return state_name, expr


def _parse_init(stmt: str, model: ParsedModel) -> bool:
  patterns = [
    r"^INIT\s*\(\s*([A-Za-z_][A-Za-z0-9_']*)\s*\)\s*=\s*(.+)$",
    r"^INIT\s+([A-Za-z_][A-Za-z0-9_']*)\s*=\s*(.+)$",
    r"^([A-Za-z_][A-Za-z0-9_']*)\s*\(\s*STARTTIME\s*\)\s*=\s*(.+)$",
  ]
  for pat in patterns:
    m = re.match(pat, stmt, re.IGNORECASE)
    if m:
      model.inits[m.group(1)] = m.group(2).strip()
      return True
  return False


def _parse_derivative(stmt: str, model: ParsedModel) -> bool:
  patterns = [
    (r"^d/dt\s*\(\s*([A-Za-z_][A-Za-z0-9_']*)\s*\)\s*=\s*(.+)$", 2),
    (r"^FLOW\s+([A-Za-z_][A-Za-z0-9_']*)\s*=\s*(.+)$", 2),
    (r"^([A-Za-z_][A-Za-z0-9_']*)\s*=\s*\1\s*\+\s*dt\s*\*\s*\((.+)\)$", 2),
    (r"^([A-Za-z_][A-Za-z0-9_']*)\s*=\s*\1\s*\(\s*t\s*-\s*dt\s*\)\s*\+\s*\((.+)\)\s*\*\s*dt$", 2),
  ]
  for pat, group_expr in patterns:
    m = re.match(pat, stmt, re.IGNORECASE)
    if m:
      var = m.group(1)
      expr = m.group(group_expr).strip()
      model.derivatives[var] = expr
      return True

  prime = _parse_prime_derivative(stmt)
  if prime:
    var, expr = prime
    model.derivatives[var] = expr
    # Ensure lower-order states exist as inits if not specified
    base_match = re.match(r"^([A-Za-z_][A-Za-z0-9_]*)'+(.*)$", var)
    if base_match:
      base = base_match.group(1)
      order = var.count("'")
      for o in range(order, 0, -1):
        sub = base + "'" * o
        model.inits.setdefault(sub, "0")
      model.inits.setdefault(base, "0")
    return True
  return False


def _parse_next(stmt: str, model: ParsedModel) -> bool:
  patterns = [
    r"^NEXT\s+([A-Za-z_][A-Za-z0-9_']*)\s*=\s*(.+)$",
    r"^([A-Za-z_][A-Za-z0-9_']*)\s*\(\s*t\s*\+\s*dt\s*\)\s*=\s*(.+)$",
  ]
  for pat in patterns:
    m = re.match(pat, stmt, re.IGNORECASE)
    if m:
      model.next_equations[m.group(1)] = m.group(2).strip()
      return True
  return False


def _parse_limit(stmt: str, model: ParsedModel) -> bool:
  m = re.match(
    r"^LIMIT\s+([A-Za-z_][A-Za-z0-9_']*)\s*(>=|<=|>|<)\s*(.+)$",
    stmt,
    re.IGNORECASE,
  )
  if m:
    model.limits.append((m.group(1), m.group(2), m.group(3).strip()))
    return True
  return False


def _parse_directive(stmt: str, model: ParsedModel) -> bool:
  m = re.match(r"^METHOD\s+(\w+)\s*$", stmt, re.IGNORECASE)
  if m:
    raw = m.group(1).upper()
    method_map = {
      "EULER": "Euler",
      "RK2": "RK2",
      "RK4": "RK4",
      "AUTO": "Auto",
      "STIFF": "Stiff",
    }
    model.method = method_map.get(raw, m.group(1))
    return True

  m = re.match(r"^DISPLAY\s+(.+)$", stmt, re.IGNORECASE)
  if m:
    names = [n.strip() for n in re.split(r",", m.group(1)) if n.strip()]
    model.display_names = names
    return True

  m = re.match(r"^RENAME\s+(\w+)\s*=\s*(\w+)\s*$", stmt, re.IGNORECASE)
  if m:
    model.renames[m.group(1).upper()] = m.group(2)
    return True

  builtin_params = {
    "STARTTIME",
    "STOPTIME",
    "DT",
    "DTMIN",
    "DTMAX",
    "TOLERANCE",
    "DTOUT",
    "ROOTTOL",
  }
  m = re.match(r"^([A-Za-z_][A-Za-z0-9_']*)\s*=\s*(.+)$", stmt)
  if m:
    name = m.group(1)
    expr = m.group(2).strip()
    upper = name.upper()
    if upper in builtin_params or name in builtin_params:
      model.parameters[upper] = _try_float(expr, name)
      return True
    # Formula equation
    model.formulas[name] = expr
    return True
  return False


def _try_float(value: str, name: str) -> float:
  try:
    return float(value)
  except ValueError:
    raise ValueError(f"Parameter {name} must be numeric, got: {value}") from None


def parse_equations(text: str) -> ParsedModel:
  model = ParsedModel()
  defaults = {
    "STARTTIME": 0.0,
    "STOPTIME": 10.0,
    "DT": 0.02,
    "DTMIN": 1e-6,
    "DTMAX": 1.0,
    "TOLERANCE": 0.01,
    "DTOUT": 0.0,
    "ROOTTOL": 0.001,
  }
  model.parameters.update(defaults)

  for stmt in _split_statements(text):
    if _parse_init(stmt, model):
      continue
    if _parse_derivative(stmt, model):
      continue
    if _parse_next(stmt, model):
      continue
    if _parse_limit(stmt, model):
      continue
    if _parse_directive(stmt, model):
      continue
    model.messages.append(f"Unrecognized statement: {stmt}")

  # Prime notation: ensure derivative states have init for each level
  for var in list(model.derivatives):
    if "'" in var:
      base = re.sub(r"'+$", "", var)
      order = len(var) - len(base)
      for o in range(order, 0, -1):
        sub = base + "'" * o
        model.inits.setdefault(sub, "0")
      model.inits.setdefault(base, "0")

  return model


def merge_parameter_overrides(
  model: ParsedModel, overrides: dict[str, float]
) -> dict[str, float]:
  params = dict(model.parameters)
  for key, value in overrides.items():
    params[key.upper()] = float(value)
    if key in model.formulas:
      model.formulas[key] = str(value)
  return params
