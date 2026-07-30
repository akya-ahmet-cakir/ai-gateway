from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from aymon_ai.application.ports import InvocationMetrics, ModelIdentity
from aymon_ai.domain.models import AlarmArtifact

from .metrics import QualityMetrics, TimingMetrics


class ToolCallObservation(BaseModel):
    tool_call_id: str | None = None
    name: str | None = None
    actual_arguments_raw: object = None
    actual_arguments_parsed: dict[str, object] | None = None
    normalized_arguments: dict[str, int] | None = None
    defaulted_fields: list[str] = Field(default_factory=list)


class BenchmarkError(BaseModel):
    code: str
    retryable: bool
    stage: str
    provider_error_type: str | None = None
    message_redacted: bool = True
    duration_ms: float | None = None


class BenchmarkResult(BaseModel):
    benchmark_id: str
    run_id: str
    timestamp: datetime
    execution: Literal["agent", "gateway"]
    mode: Literal["fixture", "live", "fake"]
    summary_mode: Literal["llm", "deterministic", "none"]
    model: ModelIdentity
    dataset_hash: str
    case_id: str
    category: str
    tags: list[str]
    repeat_index: int
    is_warmup: bool
    fixture_id: str
    fixture_scenario: str
    tool_call: ToolCallObservation
    artifact: AlarmArtifact | None = None
    response_text: str | None = None
    quality: QualityMetrics
    timings: TimingMetrics
    planning_invocation: InvocationMetrics | None = None
    summary_invocation: InvocationMetrics | None = None
    error: BenchmarkError | None = None
