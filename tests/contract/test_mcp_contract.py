import os

import pytest

from aymon_ai.config.settings import get_settings


@pytest.mark.skipif(
    os.getenv("RUN_LIVE_MCP_TESTS") != "true",
    reason="Canlı MCP contract testi RUN_LIVE_MCP_TESTS=true ile açıkça etkinleştirilir.",
)
async def test_live_mcp_get_alarms_contract() -> None:
    from aymon_ai.providers.mcp.streamable_http import StreamableHttpMcpClient

    get_settings.cache_clear()
    settings = get_settings()
    assert settings.mcp_mode == "streamable_http"
    assert settings.mcp_server_url is not None

    client = StreamableHttpMcpClient(
        server_url=settings.mcp_server_url,
        bearer_token=settings.mcp_bearer_token,
    )
    result = await client.get_alarms(offset=0, limit=1)
    assert len(result.alarms) == 1
    assert result.alarms[0].rid
