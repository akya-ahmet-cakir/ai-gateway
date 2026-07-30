import csv
from pathlib import Path

from aymon_ai.benchmark.redaction import spreadsheet_safe
from aymon_ai.benchmark.schemas.result import BenchmarkResult

COLUMNS = [
    "run_id",
    "model",
    "provider",
    "case_id",
    "category",
    "repeat_index",
    "is_warmup",
    "mode",
    "summary_mode",
    "completed",
    "tool_selection_correct",
    "argument_match",
    "invalid_call",
    "artifact_valid",
    "grounded",
    "end_to_end_ms",
    "planning_ms",
    "mcp_ms",
    "summary_ms",
    "ttft_ms",
    "error_code",
]


def write_csv(path: Path, results: list[BenchmarkResult]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=COLUMNS)
        writer.writeheader()
        for result in results:
            row = {
                "run_id": result.run_id,
                "model": result.model.model_name,
                "provider": result.model.provider,
                "case_id": result.case_id,
                "category": result.category,
                "repeat_index": result.repeat_index,
                "is_warmup": result.is_warmup,
                "mode": result.mode,
                "summary_mode": result.summary_mode,
                "completed": result.quality.completed,
                "tool_selection_correct": result.quality.tool_selection_correct,
                "argument_match": result.quality.argument_match,
                "invalid_call": result.quality.invalid_call,
                "artifact_valid": result.quality.artifact_valid,
                "grounded": result.quality.grounded,
                "end_to_end_ms": result.timings.end_to_end_ms,
                "planning_ms": result.timings.planning_ms,
                "mcp_ms": result.timings.mcp_ms,
                "summary_ms": result.timings.summary_ms,
                "ttft_ms": result.timings.ttft_ms,
                "error_code": result.error.code if result.error else "",
            }
            writer.writerow({key: spreadsheet_safe(value) for key, value in row.items()})
