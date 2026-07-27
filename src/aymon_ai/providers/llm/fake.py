import re
from collections.abc import Sequence

from aymon_ai.application.ports import ModelOutcome
from aymon_ai.domain.models import AlarmRow, ToolCall


class FakeLlm:
    """Deterministik local test modeli; gerçek model davranışını taklit etmeye çalışmaz."""

    async def decide(self, message: str) -> ModelOutcome:
        lower = message.casefold()
        if "sil" in lower or "ack yap" in lower:
            return ModelOutcome(
                text="Bu işlem ilk sürümde desteklenmiyor ve araç çağrısı yapılmadı."
            )
        if "alarm" not in lower and "alar" not in lower:
            return ModelOutcome(text="Alarm sorgusu isterseniz yardımcı olabilirim.")
        matches = re.findall(r"\b(\d{1,4})\b", message)
        limit = int(matches[-1]) if matches else 10
        return ModelOutcome(
            tool_call=ToolCall(
                id="tool_get_alarms_1", name="get_alarms", arguments={"offset": 0, "limit": limit}
            )
        )

    async def summarize_alarms(self, alarms: Sequence[AlarmRow]) -> str:
        critical = sum(alarm.priority == "critical" for alarm in alarms)
        return f"{len(alarms)} alarm bulundu; bunların {critical} tanesi kritik öncelikte."
