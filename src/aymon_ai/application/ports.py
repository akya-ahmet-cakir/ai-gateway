from collections.abc import Sequence
from typing import Protocol

from aymon_ai.domain.models import AlarmRow, ToolCall


class ModelOutcome:
    def __init__(self, text: str | None = None, tool_call: ToolCall | None = None) -> None:
        self.text = text
        self.tool_call = tool_call


class LlmPort(Protocol):
    async def decide(self, message: str) -> ModelOutcome: ...

    async def summarize_alarms(self, alarms: Sequence[AlarmRow]) -> str: ...


class McpPort(Protocol):
    async def get_alarms(self, *, offset: int, limit: int) -> list[AlarmRow]: ...
