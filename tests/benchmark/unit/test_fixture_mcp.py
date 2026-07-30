import pytest

from aymon_ai.benchmark.providers.fixture_mcp import FixtureMcpProvider
from aymon_ai.domain.errors import McpResultInvalidError, McpTimeoutError


async def test_fixture_paginates_without_repeating_rows() -> None:
    provider = FixtureMcpProvider()

    first = await provider.get_alarms(offset=0, limit=10)
    second = await provider.get_alarms(offset=10, limit=10)
    last = await provider.get_alarms(offset=35, limit=10)

    assert first.total == second.total == last.total == 40
    assert first.truncated is True
    assert last.truncated is False
    assert len(last.alarms) == 5
    assert {row.rid for row in first.alarms}.isdisjoint({row.rid for row in second.alarms})
    assert len(provider.fixture_hash) == 64


async def test_fixture_failure_scenarios_are_classified() -> None:
    with pytest.raises(McpTimeoutError):
        await FixtureMcpProvider(scenario="timeout").get_alarms(offset=0, limit=10)
    with pytest.raises(McpResultInvalidError):
        await FixtureMcpProvider(scenario="invalid_schema").get_alarms(offset=0, limit=10)
