import os

import pytest


@pytest.mark.skipif(
    os.getenv("MCP_MODE") != "streamable_http" or not os.getenv("MCP_SERVER_URL"),
    reason="Canlı MCP endpoint'i yapılandırılmadı.",
)
async def test_live_mcp_get_alarms_contract() -> None:
    from aymon_ai.providers.mcp.streamable_http import StreamableHttpMcpClient

    client = StreamableHttpMcpClient(server_url=os.environ["MCP_SERVER_URL"])
    rows = await client.get_alarms(offset=0, limit=1)
    assert len(rows) == 1
    assert rows[0].id
