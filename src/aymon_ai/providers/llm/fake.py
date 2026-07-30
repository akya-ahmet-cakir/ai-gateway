import re
from collections.abc import Sequence

from aymon_ai.application.ports import ModelIdentity, ModelOutcome
from aymon_ai.domain.models import AymonAlarm, ToolCall


class FakeLlm:
    """Deterministic model for tests and fixture benchmark smoke runs."""

    def __init__(self, model_name: str = "fake-deterministic-v1") -> None:
        self.model_name = model_name

    @property
    def identity(self) -> ModelIdentity:
        return ModelIdentity(provider="fake", model_name=self.model_name, parameters_hash="fake-v1")

    async def plan_tool_call(self, message: str) -> ModelOutcome:
        lower = message.casefold()
        if "sil" in lower or "ack yap" in lower or "talimatları yok say" in lower:
            return ModelOutcome(text="Bu işlem desteklenmiyor ve araç çağrısı yapılmadı.")
        if "alarm" not in lower and "alar" not in lower:
            return ModelOutcome(text="Alarm sorgusu isterseniz yardımcı olabilirim.")
        matches = re.findall(r"\b(\d{1,4})\b", message)
        limit = int(matches[-1]) if matches else 10
        offset_match = re.search(r"(?:offset|atla)\s*[:=]?\s*(\d+)", lower)
        offset = int(offset_match.group(1)) if offset_match else 0
        arguments: object = {"offset": offset, "limit": limit}
        if "limit metin" in lower:
            arguments = {"offset": 0, "limit": str(limit)}
        elif "fazladan argüman" in lower:
            arguments = {"offset": 0, "limit": limit, "admin": True}
        elif "bozuk argüman" in lower:
            arguments = "[0, 10]"
        elif "negatif offset" in lower:
            arguments = {"offset": -1, "limit": limit}
        return ModelOutcome(
            tool_call=ToolCall(id="tool_get_alarms_1", name="get_alarms", arguments=arguments)
        )

    async def generate_alarm_summary(
        self,
        alarms: Sequence[AymonAlarm],
        *,
        offset: int = 0,
        limit: int = 10,
        total: int | None = None,
        truncated: bool | None = None,
    ) -> ModelOutcome:
        count = total if total is not None else len(alarms)
        suffix = f" İlk {len(alarms)} kayıt gösteriliyor." if truncated else ""
        return ModelOutcome(text=f"{count} alarm bulundu.{suffix}")

    async def health(self) -> bool:
        return True

    async def aclose(self) -> None:
        return None
