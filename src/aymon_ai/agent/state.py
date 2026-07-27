from typing import NotRequired, TypedDict

from aymon_ai.domain.models import AlarmArtifact, ToolCall


class AgentState(TypedDict):
    message: str
    route: NotRequired[str]
    tool_call: NotRequired[ToolCall | None]
    tool_arguments: NotRequired[dict[str, int]]
    artifact: NotRequired[AlarmArtifact | None]
    final_text: NotRequired[str]
