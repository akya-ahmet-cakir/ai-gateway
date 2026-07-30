import math
import statistics
from collections import defaultdict
from collections.abc import Iterable

from aymon_ai.benchmark.schemas.result import BenchmarkResult

PERCENTILES = (50, 75, 90, 95, 99)


def percentile(values: list[float], percentile_value: int) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    rank = (len(ordered) - 1) * percentile_value / 100
    lower = math.floor(rank)
    upper = math.ceil(rank)
    if lower == upper:
        return ordered[lower]
    return ordered[lower] + (ordered[upper] - ordered[lower]) * (rank - lower)


def latency_statistics(results: Iterable[BenchmarkResult]) -> dict[str, dict[str, object]]:
    grouped: dict[str, list[BenchmarkResult]] = defaultdict(list)
    for result in results:
        if not result.is_warmup:
            grouped[result.model.model_name].append(result)
    return {model: _latency_group(items) for model, items in grouped.items()}


def quality_statistics(results: Iterable[BenchmarkResult]) -> dict[str, dict[str, object]]:
    grouped: dict[str, list[BenchmarkResult]] = defaultdict(list)
    for result in results:
        if not result.is_warmup:
            grouped[result.model.model_name].append(result)
    output: dict[str, dict[str, object]] = {}
    for model, items in grouped.items():
        arguments = [
            r.quality.argument_match for r in items if r.quality.argument_match is not None
        ]
        artifacts = [
            r.quality.artifact_valid for r in items if r.quality.artifact_valid is not None
        ]
        grounded = [r.quality.grounded for r in items if r.quality.grounded is not None]
        output[model] = {
            "sample_count": len(items),
            "completion_rate": _ratio(r.quality.completed for r in items),
            "tool_accuracy": _ratio(r.quality.tool_selection_correct for r in items),
            "argument_match_rate": _ratio(arguments),
            "artifact_valid_rate": _ratio(artifacts),
            "grounded_rate": _ratio(grounded),
            "invalid_call_rate": _ratio(r.quality.invalid_call for r in items),
            "failure_count": sum(r.error is not None for r in items),
        }
    return output


def _latency_group(items: list[BenchmarkResult]) -> dict[str, object]:
    successes = [r for r in items if r.error is None]
    values = [r.timings.end_to_end_ms for r in successes]
    repetitions: dict[str, int] = defaultdict(int)
    for result in successes:
        repetitions[result.case_id] += 1
    minimum_repetitions = min(repetitions.values(), default=0)
    maximum_repetitions = max(repetitions.values(), default=0)
    stats: dict[str, object] = {
        "sample_count": len(items),
        "success_count": len(successes),
        "failure_count": len(items) - len(successes),
        "repetitions_per_case_min": minimum_repetitions,
        "repetitions_per_case_max": maximum_repetitions,
        "confidence": "normal" if minimum_repetitions >= 30 else "exploratory",
    }
    if not values:
        return {
            **stats,
            "min": None,
            "mean": None,
            "median": None,
            **{f"p{p}": None for p in PERCENTILES},
            "max": None,
            "stddev": None,
            "coefficient_of_variation": None,
        }
    mean = statistics.fmean(values)
    standard_deviation = statistics.pstdev(values)
    return {
        **stats,
        "min": min(values),
        "mean": mean,
        "median": statistics.median(values),
        **{f"p{p}": percentile(values, p) for p in PERCENTILES},
        "max": max(values),
        "stddev": standard_deviation,
        "coefficient_of_variation": standard_deviation / mean if mean else None,
    }


def _ratio(values: Iterable[bool]) -> float | None:
    collected = list(values)
    return sum(collected) / len(collected) if collected else None
