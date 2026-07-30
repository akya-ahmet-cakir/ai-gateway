import json

from pydantic import BaseModel, ConfigDict, Field, StrictInt, ValidationError

from .errors import InvalidToolArgumentsError, ToolDeniedError
from .models import ToolCall


class GetAlarmsArguments(BaseModel):
    """Strict tool contract; defaults are policy normalization, not model accuracy."""

    model_config = ConfigDict(extra="forbid", strict=True)

    offset: StrictInt = Field(default=0, ge=0, le=10_000)
    limit: StrictInt = Field(default=10, ge=1, le=100)


class ToolPolicy:
    """Explicit read-only allowlist; every new tool is denied by default."""

    def __init__(self, max_alarm_limit: int = 100) -> None:
        self.max_alarm_limit = max_alarm_limit

    def authorize(self, tool_call: ToolCall) -> GetAlarmsArguments:
        if tool_call.name != "get_alarms":
            raise ToolDeniedError(
                "Bu araç izinli değil.",
                details={"tool": tool_call.name},
            )
        parsed_arguments = parse_tool_arguments(tool_call.arguments, tool_name=tool_call.name)
        try:
            arguments = GetAlarmsArguments.model_validate(parsed_arguments, strict=True)
        except ValidationError as exc:
            raise InvalidToolArgumentsError(
                "Araç parametreleri geçersiz.",
                details={
                    "tool": tool_call.name,
                    "actual_arguments_parsed": parsed_arguments,
                    "validation_errors": exc.errors(),
                },
            ) from exc
        if arguments.limit > self.max_alarm_limit:
            raise ToolDeniedError(
                "İstenen alarm sayısı izin verilen sınırı aşıyor.",
                details={"limit": arguments.limit, "maximum": self.max_alarm_limit},
            )
        return arguments


def parse_tool_arguments(raw: object, *, tool_name: str) -> dict[str, object]:
    parsed = raw
    if isinstance(raw, str):
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise InvalidToolArgumentsError(
                "Araç parametreleri geçerli JSON değil.",
                details={
                    "tool": tool_name,
                    "actual_arguments_raw_type": "str",
                },
            ) from exc
    if not isinstance(parsed, dict):
        raise InvalidToolArgumentsError(
            "Araç parametreleri bir JSON object olmalıdır.",
            details={
                "tool": tool_name,
                "actual_arguments_raw_type": type(raw).__name__,
            },
        )
    return parsed
