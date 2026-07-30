from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class BenchmarkConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = "aymon-alarm-baseline-v1"
    mode: Literal["fixture", "live", "fake"] = "fixture"
    execution: Literal["agent", "gateway"] = "agent"
    repeat: int = Field(default=3, ge=1)
    warmup_runs: int = Field(default=1, ge=0)
    timeout_seconds: float = Field(default=120, gt=0)
    randomize_case_order: bool = True
    seed: int = 42
    concurrency: int = Field(default=1, ge=1)
    summary_mode: Literal["llm", "deterministic", "none"] = "llm"
    redact: bool = True
