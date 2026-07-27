from pydantic import BaseModel, Field, ValidationError

from .errors import ToolDeniedError
from .models import ToolCall


class GetAlarmsArguments(BaseModel):
    offset: int = Field(default=0, ge=0, le=10_000)
    limit: int = Field(default=10, ge=1, le=100)


class ToolPolicy:
    """PoC için explicit allowlist; yeni bir tool varsayılan olarak reddedilir."""

    def __init__(self, max_alarm_limit: int = 100) -> None:
        self.max_alarm_limit = max_alarm_limit

    def authorize(self, tool_call: ToolCall) -> GetAlarmsArguments:
        if tool_call.name != "get_alarms":
            raise ToolDeniedError(
                "Bu araç ilk sürümde izinli değil.", details={"tool": tool_call.name}
            )
        try:
            arguments = GetAlarmsArguments.model_validate(tool_call.arguments)
        except ValidationError as exc:
            raise ToolDeniedError(
                "Araç parametreleri izin verilen aralıkta değil.",
                details={"tool": tool_call.name, "validation_errors": exc.errors()},
            ) from exc
        if arguments.limit > self.max_alarm_limit:
            raise ToolDeniedError(
                "İstenen alarm sayısı izin verilen sınırı aşıyor.",
                details={"limit": arguments.limit, "maximum": self.max_alarm_limit},
            )
        return arguments
