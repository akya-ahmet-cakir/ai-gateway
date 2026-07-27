import pytest

from aymon_ai.domain.errors import ToolDeniedError
from aymon_ai.domain.models import ToolCall
from aymon_ai.domain.policy import ToolPolicy


def test_policy_allows_bounded_get_alarms() -> None:
    arguments = ToolPolicy().authorize(
        ToolCall(id="1", name="get_alarms", arguments={"offset": 0, "limit": 10})
    )
    assert arguments.limit == 10


def test_policy_denies_unlisted_tool() -> None:
    with pytest.raises(ToolDeniedError):
        ToolPolicy().authorize(ToolCall(id="1", name="delete_alarms", arguments={}))


def test_policy_rejects_invalid_limit() -> None:
    with pytest.raises(ToolDeniedError):
        ToolPolicy().authorize(ToolCall(id="1", name="get_alarms", arguments={"limit": 101}))
