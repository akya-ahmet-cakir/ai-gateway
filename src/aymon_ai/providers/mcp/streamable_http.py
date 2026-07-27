import json

from aymon_ai.domain.errors import McpToolError
from aymon_ai.domain.models import AlarmRow


class StreamableHttpMcpClient:
    """MCP Python SDK'nin streamable HTTP transport adapter'ı."""

    def __init__(self, *, server_url: str, bearer_token: str | None = None) -> None:
        self.server_url = server_url
        self.bearer_token = bearer_token

    async def get_alarms(self, *, offset: int, limit: int) -> list[AlarmRow]:
        try:
            from mcp import ClientSession
            from mcp.client.streamable_http import streamablehttp_client

            headers = (
                {"Authorization": f"Bearer {self.bearer_token}"} if self.bearer_token else None
            )
            async with streamablehttp_client(self.server_url, headers=headers) as streams:
                read_stream, write_stream, _ = streams
                async with ClientSession(read_stream, write_stream) as session:
                    await session.initialize()
                    response = await session.call_tool(
                        "get_alarms", {"offset": offset, "limit": limit}
                    )
        except Exception as exc:  # SDK/transport hatası gateway sınırında normalize edilir.
            raise McpToolError("MCP alarm aracına ulaşılamadı.") from exc

        content = getattr(response, "structuredContent", None)
        if content is None:
            blocks = getattr(response, "content", [])
            if not blocks:
                raise McpToolError("MCP aracı boş sonuç döndürdü.")
            content = json.loads(blocks[0].text)
        rows = content.get("rows", content) if isinstance(content, dict) else content
        return [AlarmRow.model_validate(row) for row in rows]
