from datetime import UTC, datetime

from aymon_ai.application.ports import ModelIdentity
from aymon_ai.benchmark.schemas.metrics import QualityMetrics, TimingMetrics
from aymon_ai.benchmark.schemas.result import (
    BenchmarkError,
    BenchmarkResult,
    ToolCallObservation,
)
from aymon_ai.benchmark.statistics import latency_statistics, percentile


def test_percentile_interpolates_and_excludes_warmup_and_failures() -> None:
    results = [
        _result(100, warmup=True),
        _result(10),
        _result(20),
        _result(1000, failed=True),
    ]

    stats = latency_statistics(results)["fake"]

    assert percentile([10, 20], 50) == 15
    assert stats["success_count"] == 2
    assert stats["failure_count"] == 1
    assert stats["p50"] == 15
    assert stats["confidence"] == "exploratory"


def _result(
    duration: float,
    *,
    warmup: bool = False,
    failed: bool = False,
) -> BenchmarkResult:
    return BenchmarkResult(
        benchmark_id="bench",
        run_id=f"run-{duration}-{warmup}-{failed}",
        timestamp=datetime.now(UTC),
        execution="agent",
        mode="fixture",
        summary_mode="none",
        model=ModelIdentity(provider="fake", model_name="fake"),
        dataset_hash="hash",
        case_id="case",
        category="tool_selection",
        tags=[],
        repeat_index=0,
        is_warmup=warmup,
        fixture_id="alarms-v1",
        fixture_scenario="success",
        tool_call=ToolCallObservation(),
        quality=QualityMetrics(
            tool_selection_correct=True,
            completed=not failed,
        ),
        timings=TimingMetrics(end_to_end_ms=duration),
        error=BenchmarkError(
            code="FAIL",
            retryable=False,
            stage="test",
        )
        if failed
        else None,
    )
