from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class ObservedPoint(BaseModel):
    time: float
    value: float


class ObservedSeries(BaseModel):
    variable: str
    points: list[ObservedPoint] = Field(default_factory=list)
    color: str | None = None
    label: str | None = None


class SimulateRequest(BaseModel):
    equations: str
    method: Literal["Euler", "RK2", "RK4", "Auto", "Stiff"] | None = None
    parameter_overrides: dict[str, float] = Field(default_factory=dict)
    variables_to_plot: list[str] | None = None
    observed_data: list[ObservedSeries] = Field(default_factory=list)


class SimulateResponse(BaseModel):
    time: list[float]
    variables: dict[str, list[float]]
    parameters: dict[str, float]
    method: str
    state_names: list[str]
    display_names: list[str] | None
    messages: list[str] = Field(default_factory=list)


class ParseRequest(BaseModel):
    equations: str


class ParseResponse(BaseModel):
    parameters: dict[str, float]
    state_variables: list[str]
    algebraic_variables: list[str]
    method: str
    display_names: list[str] | None
    messages: list[str] = Field(default_factory=list)


class ExampleModel(BaseModel):
    id: str
    name: str
    description: str
    equations: str


class ExamplesResponse(BaseModel):
    examples: list[ExampleModel]
