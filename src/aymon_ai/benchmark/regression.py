from pathlib import Path
from typing import Literal

from aymon_ai.benchmark.reporting.jsonl_writer import load_results
from aymon_ai.benchmark.schemas.report import GateResult, QualityGates
from aymon_ai.benchmark.statistics import latency_statistics, quality_statistics


def compare_results(
    current_path: Path,
    baseline_path: Path,
    gates: QualityGates | None = None,
) -> tuple[dict[str, object], GateResult]:
    current = load_results(current_path)
    baseline = load_results(baseline_path)
    current_quality = quality_statistics(current)
    baseline_quality = quality_statistics(baseline)
    current_latency = latency_statistics(current)
    baseline_latency = latency_statistics(baseline)
    gate_config = gates or QualityGates()
    failures: list[str] = []
    comparisons: dict[str, object] = {}
    for model, quality in current_quality.items():
        base_quality = baseline_quality.get(model, {})
        latency = current_latency.get(model, {})
        base_latency = baseline_latency.get(model, {})
        deltas = {
            "tool_accuracy_delta": _delta(
                quality.get("tool_accuracy"), base_quality.get("tool_accuracy")
            ),
            "argument_match_delta": _delta(
                quality.get("argument_match_rate"), base_quality.get("argument_match_rate")
            ),
            "completion_delta": _delta(
                quality.get("completion_rate"), base_quality.get("completion_rate")
            ),
            "p95_regression_percent": _percent_delta(
                latency.get("p95"), base_latency.get("p95")
            ),
        }
        comparisons[model] = deltas
        _apply_gates(model, quality, deltas, gate_config, failures)
    status: Literal["PASS", "WARN", "FAIL"] = "FAIL" if failures else "PASS"
    return comparisons, GateResult(status=status, failures=failures)


def _apply_gates(
    model: str,
    quality: dict[str, object],
    deltas: dict[str, float | None],
    gates: QualityGates,
    failures: list[str],
) -> None:
    checks = [
        ("tool accuracy", quality.get("tool_accuracy"), gates.minimum_tool_accuracy, "min"),
        (
            "argument exact",
            quality.get("argument_match_rate"),
            gates.minimum_argument_exact,
            "min",
        ),
        (
            "completion",
            quality.get("completion_rate"),
            gates.minimum_completion_rate,
            "min",
        ),
        (
            "invalid call",
            quality.get("invalid_call_rate"),
            gates.maximum_invalid_call_rate,
            "max",
        ),
        (
            "p95 regression",
            deltas.get("p95_regression_percent"),
            gates.maximum_p95_regression_percent,
            "max",
        ),
    ]
    for label, value, threshold, direction in checks:
        if value is None:
            continue
        numeric = _as_float(value)
        if numeric is None:
            continue
        failed = numeric < threshold if direction == "min" else numeric > threshold
        if failed:
            failures.append(f"{model}: {label} gate failed ({value} vs {threshold})")


def _delta(current: object, baseline: object) -> float | None:
    current_number = _as_float(current)
    baseline_number = _as_float(baseline)
    if current_number is None or baseline_number is None:
        return None
    return current_number - baseline_number


def _percent_delta(current: object, baseline: object) -> float | None:
    current_number = _as_float(current)
    baseline_number = _as_float(baseline)
    if current_number is None or baseline_number in {None, 0}:
        return None
    return (current_number - baseline_number) / baseline_number * 100


def _as_float(value: object) -> float | None:
    if isinstance(value, int | float) and not isinstance(value, bool):
        return float(value)
    return None
