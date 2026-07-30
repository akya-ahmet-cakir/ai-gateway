import json
from time import perf_counter
from typing import NoReturn

import httpx
from pydantic import ValidationError

from aymon_ai.domain.errors import (
    McpConnectionError,
    McpInputInvalidError,
    McpProtocolError,
    McpResultInvalidError,
    McpTimeoutError,
    McpToolNotFoundError,
    McpTransportError,
    McpUnknownError,
)
from aymon_ai.domain.models import AlarmQueryResult


class StreamableHttpMcpClient:
    """MCP streamable HTTP adapter with explicit error classification."""

    def __init__(
        self,
        *,
        server_url: str,
        bearer_token: str | None = None,
        timeout_seconds: float = 30,
    ) -> None:
        self.server_url = server_url
        self.bearer_token = bearer_token
        self.timeout_seconds = timeout_seconds

    async def get_alarms(self, *, offset: int, limit: int) -> AlarmQueryResult:
        started = perf_counter()
        try:
            from mcp import ClientSession
            from mcp.client.streamable_http import streamable_http_client

            headers = (
                {"Authorization": f"Bearer {self.bearer_token}"} if self.bearer_token else None
            )
            async with httpx.AsyncClient(
                headers=headers,
                timeout=self.timeout_seconds,
            ) as http_client:
                async with streamable_http_client(
                    self.server_url,
                    http_client=http_client,
                ) as streams:
                    read_stream, write_stream, _ = streams
                    async with ClientSession(read_stream, write_stream) as session:
                        await session.initialize()
                        response = await session.call_tool(
                            "get_alarms",
                            {"offset": offset, "limit": limit},
                        )
        except Exception as exc:
            _raise_classified(exc, (perf_counter() - started) * 1000)

        try:
            content = getattr(response, "structuredContent", None)
            if content is None:
                blocks = getattr(response, "content", [])
                if not blocks or not hasattr(blocks[0], "text"):
                    raise ValueError("empty MCP result")
                content = json.loads(blocks[0].text)
            return AlarmQueryResult.model_validate(content)
        except (json.JSONDecodeError, TypeError, ValueError, ValidationError) as exc:
            raise McpResultInvalidError(
                "MCP alarm sonucu beklenen sözleşmeye uymuyor.",
                details=_details(
                    "result_validation",
                    (perf_counter() - started) * 1000,
                ),
            ) from exc


def _raise_classified(exc: Exception, duration_ms: float) -> NoReturn:
    name = type(exc).__name__.casefold()
    details = _details(type(exc).__name__, duration_ms)
    if isinstance(exc, TimeoutError | httpx.TimeoutException) or "timeout" in name:
        raise McpTimeoutError("MCP isteği zaman aşımına uğradı.", details=details) from exc
    if isinstance(exc, httpx.ConnectError) or "connection" in name or "connect" in name:
        raise McpConnectionError("MCP bağlantısı kurulamadı.", details=details) from exc
    if "toolnotfound" in name or ("tool" in name and "notfound" in name):
        raise McpToolNotFoundError("MCP aracı bulunamadı.", details=details) from exc
    if "validation" in name or "invalidparams" in name or "input" in name:
        raise McpInputInvalidError("MCP araç girdisi reddedildi.", details=details) from exc
    if "protocol" in name or "jsonrpc" in name:
        raise McpProtocolError("MCP protokol hatası.", details=details) from exc
    if isinstance(exc, httpx.TransportError) or "transport" in name:
        raise McpTransportError("MCP taşıma hatası.", details=details) from exc
    raise McpUnknownError("Bilinmeyen MCP hatası.", details=details) from exc


def _details(provider_error_type: str, duration_ms: float) -> dict[str, object]:
    return {
        "stage": "mcp",
        "provider_error_type": provider_error_type,
        "message_redacted": True,
        "duration_ms": round(duration_ms, 3),
    }
