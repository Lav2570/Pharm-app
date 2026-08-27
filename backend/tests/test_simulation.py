"""Tests for Madonna Web simulation engine."""

from app.model import CompiledModel
from app.parser import parse_equations
from app.solvers import simulate


def test_exponential_decay():
  eq = """
  METHOD RK4
  STARTTIME = 0
  STOPTIME = 5
  DT = 0.1
  k = 0.5
  INIT A = 100
  d/dt(A) = -k * A
  """
  model = CompiledModel.from_text(eq)
  result = simulate(model, "RK4")
  assert len(result.time) > 1
  final_a = result.variables["A"][-1]
  expected = 100 * (2.718281828 ** (-0.5 * 5))
  assert abs(final_a - expected) < 1.0


def test_prime_notation():
  eq = """
  STARTTIME = 0
  STOPTIME = 3.14
  DT = 0.01
  INIT x = 1
  INIT x' = 0
  x'' = -x
  """
  model = CompiledModel.from_text(eq)
  result = simulate(model, "Euler")
  assert "x" in result.variables


def test_flow_syntax():
  eq = """
  INIT y = 0
  FLOW y = 1
  STOPTIME = 2
  DT = 0.5
  """
  model = CompiledModel.from_text(eq)
  result = simulate(model, "Euler")
  assert result.variables["y"][-1] > 1.5


def test_all_methods():
  eq = """
  INIT z = 1
  d/dt(z) = -z
  STOPTIME = 1
  DT = 0.1
  """
  for method in ["Euler", "RK2", "RK4", "Auto", "Stiff"]:
    model = CompiledModel.from_text(eq)
    result = simulate(model, method)
    assert result.variables["z"][-1] < 1.0


def test_comments():
  eq = """
  ; comment line
  { block comment }
  INIT a = 10
  d/dt(a) = -0.1 * a ; decay
  STOPTIME = 1
  DT = 0.1
  """
  parsed = parse_equations(eq)
  assert "a" in parsed.inits
