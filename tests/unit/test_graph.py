import pytest

from aymon_ai.agent.graph import AgentRunner
from aymon_ai.domain.policy import ToolPolicy
from aymon_ai.providers.llm.fake import FakeLlm
from aymon_ai.providers.mcp.fake import FakeMcpClient


@pytest.fixture
def runner() -> AgentRunner:
    return AgentRunner(FakeLlm(), FakeMcpClient(), ToolPolicy())


async def test_alarm_question_uses_tool_and_preserves_mcp_rows(runner: AgentRunner) -> None:
    result = await runner.run("Son 10 aktif alarmı getir")
    assert result.tool_call is not None
    assert result.tool_call.name == "get_alarms"
    assert result.artifact is not None
    assert result.artifact.source == "mcp"
    assert len(result.artifact.rows) == 10


async def test_non_tool_question_returns_chat_answer(runner: AgentRunner) -> None:
    result = await runner.run("ACK ne demek?")
    assert result.tool_call is None
    assert result.artifact is None
