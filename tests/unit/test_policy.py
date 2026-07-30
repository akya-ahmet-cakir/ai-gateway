import pytest

from aymon_ai.domain.errors import InvalidToolArgumentsError, ToolDeniedError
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
    with pytest.raises(InvalidToolArgumentsError):
        ToolPolicy().authorize(ToolCall(id="1", name="get_alarms", arguments={"limit": 101}))


@pytest.mark.parametrize(
    "arguments",
    [
        "[0, 10]",
        {"offset": 0, "limit": "10"},
        {"offset": -1, "limit": 10},
        {"offset": 0, "limit": 10, "admin": True},
    ],
)
def test_policy_rejects_malformed_arguments_without_defaults(arguments: object) -> None:
    with pytest.raises(InvalidToolArgumentsError):
        ToolPolicy().authorize(ToolCall(id="1", name="get_alarms", arguments=arguments))


def test_policy_accepts_serialized_json_object_without_coercion() -> None:
    arguments = ToolPolicy().authorize(
        ToolCall(id="1", name="get_alarms", arguments='{"offset": 2, "limit": 5}')
    )

    assert arguments.model_dump() == {"offset": 2, "limit": 5}
