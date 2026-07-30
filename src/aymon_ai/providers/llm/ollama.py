import hashlib
import json
from collections.abc import Mapping, Sequence
from typing import Any

import httpx

from aymon_ai.application.ports import (
    InvocationMetrics,
    ModelIdentity,
    ModelOutcome,
)
from aymon_ai.domain.errors import GatewayError
from aymon_ai.domain.models import AymonAlarm, ToolCall
from aymon_ai.domain.tools import benchmark_tool_registry


class OllamaLlm:
    """Reusable Ollama provider with lossless benchmark telemetry."""

    def __init__(
        self,
        *,
        base_url: str,
        model: str,
        timeout_seconds: float,
        context_size: int | None = None,
        temperature: float = 0,
        keep_alive: str = "5m",
        tools: list[dict[str, object]] | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout_seconds = timeout_seconds
        self.context_size = context_size
        self.temperature = temperature
        self.keep_alive = keep_alive
        self.tools = tools or benchmark_tool_registry()
        self._client = httpx.AsyncClient(base_url=self.base_url, timeout=self.timeout_seconds)
        self._digest: str | None = None

    @property
    def identity(self) -> ModelIdentity:
        parameters = {
            "context_size": self.context_size,
            "temperature": self.temperature,
            "keep_alive": self.keep_alive,
        }
        digest = hashlib.sha256(
            json.dumps(parameters, sort_keys=True).encode("utf-8")
        ).hexdigest()
        return ModelIdentity(
            provider="ollama",
            model_name=self.model,
            model_digest=self._digest,
            context_size=self.context_size,
            parameters_hash=digest,
        )

    async def plan_tool_call(self, message: str) -> ModelOutcome:
        payload: dict[str, object] = {
            "model": self.model,
            "stream": False,
            "keep_alive": self.keep_alive,
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "AyMON alarm sorgularında yalnız gerekli aracı çağır. "
                        "Yazma, silme ve ACK işlemi önerme."
                    ),
                },
                {"role": "user", "content": message},
            ],
            "tools": self.tools,
            "options": self._options(),
        }
        response_data = await self._chat(payload)
        message_data = response_data.get("message", {})
        metrics = self._metrics(response_data)
        if isinstance(message_data, Mapping):
            tool_calls = message_data.get("tool_calls")
            if isinstance(tool_calls, list) and tool_calls and isinstance(tool_calls[0], Mapping):
                call = tool_calls[0].get("function")
                if isinstance(call, Mapping) and isinstance(call.get("name"), str):
                    return ModelOutcome(
                        tool_call=ToolCall(
                            id="ollama_tool_1",
                            name=call["name"],
                            arguments=call.get("arguments"),
                        ),
                        metrics=metrics,
                    )
            content = message_data.get("content")
            return ModelOutcome(
                text=content if isinstance(content, str) and content else "Model yanıt üretmedi.",
                metrics=metrics,
            )
        raise GatewayError(
            "Yerel model geçersiz yanıt döndürdü.",
            details={"provider": "ollama"},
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
        total_value = total if total is not None else len(alarms)
        summary_input: dict[str, object] = {
            "query": {"offset": offset, "limit": limit},
            "result": {
                "total": total_value,
                "returned_count": len(alarms),
                "truncated": bool(truncated),
            },
            "rows": [alarm.model_dump() for alarm in alarms],
        }
        payload: dict[str, object] = {
            "model": self.model,
            "stream": False,
            "keep_alive": self.keep_alive,
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "MCP alarm verisini kısa, Türkçe ve yalnız sağlanan verilere "
                        "dayanarak özetle. "
                        "Toplam, gösterilen kayıt ve kırpılma bilgisini koru."
                    ),
                },
                {
                    "role": "user",
                    "content": json.dumps(summary_input, ensure_ascii=False),
                },
            ],
            "options": self._options(),
        }
        response_data = await self._chat(payload)
        message_data = response_data.get("message", {})
        content = message_data.get("content") if isinstance(message_data, Mapping) else None
        fallback = f"{total_value} alarm bulundu."
        return ModelOutcome(
            text=content if isinstance(content, str) and content else fallback,
            metrics=self._metrics(response_data),
        )

    async def health(self) -> bool:
        try:
            response = await self._client.get("/api/tags")
            response.raise_for_status()
            return True
        except httpx.HTTPError:
            return False

    async def aclose(self) -> None:
        await self._client.aclose()

    def _options(self) -> dict[str, object]:
        options: dict[str, object] = {"temperature": self.temperature}
        if self.context_size is not None:
            options["num_ctx"] = self.context_size
        return options

    async def _chat(self, payload: dict[str, object]) -> dict[str, Any]:
        try:
            response = await self._client.post("/api/chat", json=payload)
            response.raise_for_status()
            response_data = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise GatewayError(
                "Yerel model servisine ulaşılamadı veya geçersiz yanıt verdi.",
                details={"provider": "ollama"},
            ) from exc
        if not isinstance(response_data, dict):
            raise GatewayError(
                "Yerel model geçersiz yanıt döndürdü.",
                details={"provider": "ollama"},
            )
        model_value = response_data.get("model")
        if isinstance(model_value, str) and "@" in model_value:
            self._digest = model_value.rsplit("@", 1)[-1]
        return response_data

    @staticmethod
    def _metrics(data: Mapping[str, object]) -> InvocationMetrics:
        prompt_count = _integer(data.get("prompt_eval_count"))
        eval_count = _integer(data.get("eval_count"))
        prompt_ns = _number(data.get("prompt_eval_duration"))
        eval_ns = _number(data.get("eval_duration"))
        finish_reason_value = data.get("done_reason")
        finish_reason = finish_reason_value if isinstance(finish_reason_value, str) else None
        return InvocationMetrics(
            input_tokens=prompt_count,
            output_tokens=eval_count,
            total_duration_ms=_ns_to_ms(data.get("total_duration")),
            load_duration_ms=_ns_to_ms(data.get("load_duration")),
            prompt_eval_duration_ms=_ns_to_ms(data.get("prompt_eval_duration")),
            eval_duration_ms=_ns_to_ms(data.get("eval_duration")),
            prompt_tokens_per_second=_rate(prompt_count, prompt_ns),
            decode_tokens_per_second=_rate(eval_count, eval_ns),
            finish_reason=finish_reason,
            raw_metadata={
                key: value
                for key, value in data.items()
                if key
                in {
                    "model",
                    "created_at",
                    "done",
                    "done_reason",
                    "total_duration",
                    "load_duration",
                    "prompt_eval_count",
                    "prompt_eval_duration",
                    "eval_count",
                    "eval_duration",
                }
            },
        )


def _number(value: object) -> float | None:
    return float(value) if isinstance(value, int | float) and not isinstance(value, bool) else None


def _integer(value: object) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def _ns_to_ms(value: object) -> float | None:
    number = _number(value)
    return number / 1_000_000 if number is not None else None


def _rate(tokens: int | None, duration_ns: float | None) -> float | None:
    if tokens is None or duration_ns is None or duration_ns <= 0:
        return None
    return tokens / (duration_ns / 1_000_000_000)
