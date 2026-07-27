from typing import Literal

from pydantic import BaseModel, Field


class ToolCall(BaseModel):
    id: str
    name: str
    arguments: dict[str, object]


class AlarmRow(BaseModel):
    id: str
    timestamp: str
    priority: Literal["critical", "high", "medium", "low"]
    description: str
    acknowledged: bool
    site_id: str


class AlarmArtifact(BaseModel):
    type: Literal["alarm_table"] = "alarm_table"
    schema_version: Literal["1.0"] = "1.0"
    title: str = "Alarmlar"
    rows: list[AlarmRow] = Field(default_factory=list)
    source: Literal["mcp"] = "mcp"
