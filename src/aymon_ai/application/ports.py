from collections.abc import Sequence
from typing import Protocol

from pydantic import BaseModel, Field

from aymon_ai.domain.models import AlarmQueryResult, AymonAlarm, ToolCall


class ModelIdentity(BaseModel):
    provider: str
    provider_version: str | None = None
    model_name: str
    model_digest: str | None = None
    quantization: str | None = None
    context_size: int | None = None
    parameters_hash: str = ""


class InvocationMetrics(BaseModel):
    input_tokens: int | None = None
    output_tokens: int | None = None
    total_duration_ms: float | None = None
    load_duration_ms: float | None = None
    prompt_eval_duration_ms: float | None = None
    eval_duration_ms: float | None = None
    prompt_tokens_per_second: float | None = None
    decode_tokens_per_second: float | None = None
    finish_reason: str | None = None
    raw_metadata: dict[str, object] = Field(default_factory=dict)


class ModelOutcome:
    def __init__(
        self,
        text: str | None = None,
        tool_call: ToolCall | None = None,
        metrics: InvocationMetrics | None = None,
    ) -> None:
        self.text = text
        self.tool_call = tool_call
        self.metrics = metrics or InvocationMetrics()


class LlmPort(Protocol):
    @property
    def identity(self) -> ModelIdentity: ...

    async def plan_tool_call(self, message: str) -> ModelOutcome: ...

    async def generate_alarm_summary(
        self,
        alarms: Sequence[AymonAlarm],
        *,
        offset: int = 0,
        limit: int = 10,
        total: int | None = None,
        truncated: bool | None = None,
    ) -> ModelOutcome: ...

    async def health(self) -> bool: ...

    async def aclose(self) -> None: ...


class McpPort(Protocol):
    async def get_alarms(self, *, offset: int, limit: int) -> AlarmQueryResult: ...
