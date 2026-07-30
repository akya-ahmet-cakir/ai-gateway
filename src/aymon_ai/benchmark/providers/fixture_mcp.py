import hashlib
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from aymon_ai.domain.errors import (
    McpResultInvalidError,
    McpTimeoutError,
    McpTransportError,
)
from aymon_ai.domain.models import AlarmQueryResult, AymonAlarm

FixtureScenario = Literal[
    "success",
    "empty",
    "timeout",
    "partial",
    "invalid_schema",
    "transport_error",
]


class AlarmFixture(BaseModel):
    model_config = ConfigDict(extra="forbid")

    fixture_id: str
    schema_version: str
    generated_at: str
    sanitized: bool
    alarms: list[AymonAlarm] = Field(min_length=30)


class FixtureMcpProvider:
    """Deterministic, sanitized and correctly paginated MCP provider."""

    def __init__(
        self,
        fixture_path: Path | None = None,
        scenario: FixtureScenario = "success",
    ) -> None:
        self.fixture_path = fixture_path or (
            Path(__file__).parents[2] / "evaluation" / "fixtures" / "alarms_v1.json"
        )
        raw = self.fixture_path.read_bytes()
        self.fixture_hash = hashlib.sha256(raw).hexdigest()
        self.fixture = AlarmFixture.model_validate_json(raw)
        self.scenario = scenario

    @property
    def identity(self) -> dict[str, str]:
        return {
            "fixture_id": self.fixture.fixture_id,
            "fixture_version": self.fixture.schema_version,
            "fixture_hash": self.fixture_hash,
            "scenario": self.scenario,
        }

    async def get_alarms(self, *, offset: int, limit: int) -> AlarmQueryResult:
        if self.scenario == "timeout":
            raise McpTimeoutError(
                "Fixture MCP zaman aşımı.",
                details=_error_details("fixture_timeout", 0.0),
            )
        if self.scenario == "transport_error":
            raise McpTransportError(
                "Fixture MCP taşıma hatası.",
                details=_error_details("fixture_transport_error", 0.0),
            )
        if self.scenario == "invalid_schema":
            raise McpResultInvalidError(
                "Fixture MCP sonucu geçersiz.",
                details=_error_details("fixture_invalid_schema", 0.0),
            )
        if self.scenario == "empty":
            return AlarmQueryResult(total=0, truncated=False, alarms=[])

        alarms = self.fixture.alarms
        rows = alarms[offset : offset + limit]
        total = len(alarms)
        if self.scenario == "partial" and rows:
            rows = rows[: max(1, len(rows) // 2)]
        return AlarmQueryResult(
            total=total,
            truncated=offset + len(rows) < total,
            alarms=[row.model_copy(deep=True) for row in rows],
        )


def _error_details(provider_type: str, duration_ms: float) -> dict[str, object]:
    return {
        "stage": "mcp",
        "provider_error_type": provider_type,
        "message_redacted": True,
        "duration_ms": duration_ms,
    }
