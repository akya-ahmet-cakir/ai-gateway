from typing import Literal

from pydantic import BaseModel, Field


class ToolCall(BaseModel):
    id: str
    name: str
    arguments: object


class AymonAlarm(BaseModel):
    """AyMON ``get_alarms`` aracının yayınlanmış gerçek satır sözleşmesi."""

    tim: str
    doc: str
    rid: str
    atr: str
    txt: str
    pri: str
    stap: str
    stan: str
    ack: str
    fnc: str


class AlarmQueryResult(BaseModel):
    """AyMON'un sayfalı alarm sonucu; UI devam sayfası isteyebilmek için metadata korunur."""

    total: int = Field(ge=0)
    truncated: bool
    alarms: list[AymonAlarm] = Field(default_factory=list)


class AlarmArtifact(BaseModel):
    type: Literal["alarm_table"] = "alarm_table"
    schema_version: Literal["1.0"] = "1.0"
    title: str = "Alarmlar"
    rows: list[AymonAlarm] = Field(default_factory=list)
    total: int = Field(ge=0)
    truncated: bool
    offset: int = Field(default=0, ge=0)
    limit: int = Field(default=10, ge=1, le=100)
    source: Literal["mcp"] = "mcp"


"""
{
  "total": 123,
  "truncated": true,
  "alarms": [
    {
      "tim": "...",
      "doc": "...",
      "rid": "...",
      "txt": "...",
      "pri": 0,
      "ack": "...",
      "stap": "...",
      "stan": "...",
      "fnc": "...",
      "atr": "..."
    }
  ]
}
"""
