import json
from pathlib import Path

from aymon_ai.domain.models import AlarmQueryResult


def test_real_get_alarms_fixture_parses_without_losing_pagination() -> None:
    fixture_path = Path(__file__).parents[1] / "fixtures" / "mcp_get_alarms_v1.json"
    result = AlarmQueryResult.model_validate(json.loads(fixture_path.read_text(encoding="utf-8")))

    assert result.total == 2
    assert result.truncated is True
    assert result.alarms[0].rid == "redacted-alarm-id"
    assert result.alarms[0].pri == "3"
