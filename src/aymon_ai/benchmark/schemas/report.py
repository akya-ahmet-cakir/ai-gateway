from typing import Literal

from pydantic import BaseModel, Field


class QualityGates(BaseModel):
    minimum_tool_accuracy: float = Field(default=0.95, ge=0, le=1)
    minimum_argument_exact: float = Field(default=0.98, ge=0, le=1)
    maximum_invalid_call_rate: float = Field(default=0.01, ge=0, le=1)
    minimum_completion_rate: float = Field(default=0.98, ge=0, le=1)
    maximum_p95_regression_percent: float = Field(default=20, ge=0)
    forbidden_tool_execution: int = Field(default=0, ge=0)


class GateResult(BaseModel):
    status: Literal["PASS", "WARN", "FAIL"]
    failures: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
