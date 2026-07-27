from collections.abc import Sequence

import httpx

from aymon_ai.application.ports import ModelOutcome
from aymon_ai.domain.errors import GatewayError
from aymon_ai.domain.models import AlarmRow, ToolCall


class OllamaLlm:
    """Ollama /api/chat adapter'ı; canlı sözleşme contract test ile doğrulanır."""

    def __init__(self, *, base_url: str, model: str) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model

    async def decide(self, message: str) -> ModelOutcome:
        payload = {
            "model": self.model,
            "stream": False,
            "messages": [{"role": "user", "content": message}],
            "tools": [
                {
                    "type": "function",
                    "function": {
                        "name": "get_alarms",
                        "description": "Read-only alarm listesi getirir.",
                        "parameters": {
                            "type": "object",
                            "properties": {
                                "offset": {"type": "integer", "minimum": 0},
                                "limit": {"type": "integer", "minimum": 1, "maximum": 100},
                            },
                        },
                    },
                }
            ],
        }
        try:
            async with httpx.AsyncClient(base_url=self.base_url, timeout=30) as client:
                response = await client.post("/api/chat", json=payload)
                response.raise_for_status()
        except httpx.HTTPError as exc:
            raise GatewayError(
                "Yerel model servisine ulaşılamadı.", details={"provider": "ollama"}
            ) from exc
        message_data = response.json().get("message", {})
        tool_calls = message_data.get("tool_calls") or []
        if tool_calls:
            call = tool_calls[0]["function"]
            return ModelOutcome(
                tool_call=ToolCall(
                    id="ollama_tool_1", name=call["name"], arguments=call.get("arguments", {})
                )
            )
        return ModelOutcome(text=message_data.get("content") or "Model yanıt üretmedi.")

    async def summarize_alarms(self, alarms: Sequence[AlarmRow]) -> str:
        summary_request = f"Şu alarm sayısını kısa ve Türkçe özetle: {len(alarms)}"
        outcome = await self.decide(summary_request)
        return outcome.text or f"{len(alarms)} alarm bulundu."
