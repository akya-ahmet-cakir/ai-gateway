from pydantic import BaseModel


class TimingMetrics(BaseModel):
    planning_ms: float | None = None
    mcp_ms: float | None = None
    summary_ms: float | None = None
    end_to_end_ms: float
    ttft_ms: float | None = None


class QualityMetrics(BaseModel):
    tool_selection_correct: bool
    argument_match: bool | None = None
    artifact_valid: bool | None = None
    grounded: bool | None = None
    completed: bool
    invalid_call: bool = False
