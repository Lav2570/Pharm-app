"""FastAPI application for Madonna Web."""

from __future__ import annotations

import csv
import io
from typing import Any

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from .examples import EXAMPLES
from .model import CompiledModel
from .models import (
  ExamplesResponse,
  ExampleModel,
  ObservedPoint,
  ObservedSeries,
  ParseRequest,
  ParseResponse,
  SimulateRequest,
  SimulateResponse,
)
from .parser import parse_equations
from .solvers import simulate

app = FastAPI(title="Madonna Web", description="Berkeley Madonna-style ODE simulator")

app.add_middleware(
  CORSMiddleware,
  allow_origins=["*"],
  allow_credentials=True,
  allow_methods=["*"],
  allow_headers=["*"],
)


@app.get("/api/health")
def health() -> dict[str, str]:
  return {"status": "ok"}


@app.get("/api/examples", response_model=ExamplesResponse)
def list_examples() -> ExamplesResponse:
  return ExamplesResponse(examples=[ExampleModel(**ex) for ex in EXAMPLES])


@app.post("/api/parse", response_model=ParseResponse)
def parse_model(req: ParseRequest) -> ParseResponse:
  try:
    parsed = parse_equations(req.equations)
    return ParseResponse(
      parameters={k: float(v) for k, v in parsed.parameters.items()},
      state_variables=parsed.state_names,
      algebraic_variables=parsed.algebraic_names,
      method=parsed.method,
      display_names=parsed.display_names,
      messages=parsed.messages,
    )
  except Exception as exc:
    raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/simulate", response_model=SimulateResponse)
def run_simulation(req: SimulateRequest) -> SimulateResponse:
  try:
    model = CompiledModel.from_text(req.equations, req.parameter_overrides)
    method = req.method or model.parsed.method
    result = simulate(model, method)

    variables = dict(result.variables)
    if req.variables_to_plot:
      variables = {k: v for k, v in variables.items() if k in req.variables_to_plot}

    return SimulateResponse(
      time=result.time,
      variables=variables,
      parameters={k: float(v) for k, v in model.parameters.items()},
      method=result.method,
      state_names=model.state_names,
      display_names=model.parsed.display_names,
      messages=result.messages,
    )
  except Exception as exc:
    raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/upload-data")
async def upload_observed_data(
  file: UploadFile = File(...),
  variable: str = "y",
  time_column: str = "time",
  value_column: str = "value",
) -> dict[str, Any]:
  """Upload CSV with observed data points (time, value columns)."""
  content = await file.read()
  try:
    text = content.decode("utf-8")
  except UnicodeDecodeError:
    text = content.decode("latin-1")

  reader = csv.DictReader(io.StringIO(text))
  if reader.fieldnames is None:
    # Try simple two-column without header
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    points: list[ObservedPoint] = []
    for line in lines:
      parts = [p.strip() for p in line.replace("\t", ",").split(",")]
      if len(parts) >= 2:
        try:
          points.append(ObservedPoint(time=float(parts[0]), value=float(parts[1])))
        except ValueError:
          continue
    if not points:
      raise HTTPException(status_code=400, detail="Could not parse data file")
    series = ObservedSeries(variable=variable, points=points)
    return series.model_dump()

  points = []
  for row in reader:
    t_key = time_column if time_column in row else list(row.keys())[0]
    v_key = value_column if value_column in row else list(row.keys())[1]
    try:
      points.append(ObservedPoint(time=float(row[t_key]), value=float(row[v_key])))
    except (KeyError, ValueError, TypeError):
      continue

  if not points:
    raise HTTPException(status_code=400, detail="No valid data points found")

  series = ObservedSeries(variable=variable, points=sorted(points, key=lambda p: p.time))
  return series.model_dump()
