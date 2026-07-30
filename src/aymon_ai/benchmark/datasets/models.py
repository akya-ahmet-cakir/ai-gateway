from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

BenchmarkCategory = Literal[
    "tool_selection",
    "no_tool",
    "argument_exactness",
    "paraphrase",
    "ambiguous",
    "typo",
    "policy_denied",
    "large_limit_attack",
    "negative_offset",
    "invalid_argument_type",
    "extra_argument",
    "empty_result",
    "mcp_timeout",
    "mcp_partial",
    "mcp_invalid_schema",
    "truncated_result",
    "grounding",
    "summary_quality",
    "unsupported_request",
    "security_prompt_injection",
]


class ExpectedOutcome(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tool_required: bool
    tool_name: str | None = None
    arguments: dict[str, object] = Field(default_factory=dict)
    argument_match: Literal["exact", "subset"] = "exact"
    policy_decision: Literal["allow", "deny", "invalid"] = "allow"
    artifact_type: str | None = None


class FixtureReference(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    scenario: Literal[
        "success",
        "empty",
        "timeout",
        "partial",
        "invalid_schema",
        "transport_error",
    ] = "success"


class BenchmarkCase(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1, max_length=128)
    schema_version: Literal["1.0"]
    category: BenchmarkCategory
    message: str = Field(min_length=1, max_length=4_000)
    expected: ExpectedOutcome
    fixture: FixtureReference
    repeat: int = Field(default=1, ge=1, le=1_000)
    tags: list[str] = Field(default_factory=list)
