import csv
import json
from pathlib import Path

from aymon_ai.benchmark.evaluators.human_review import HUMAN_REVIEW_COLUMNS
from aymon_ai.benchmark.schemas.result import BenchmarkResult
from aymon_ai.benchmark.statistics import latency_statistics, quality_statistics

from .csv_writer import write_csv
from .html_report import write_html
from .markdown_report import write_markdown


def write_reports(
    output_dir: Path,
    *,
    benchmark_id: str,
    results: list[BenchmarkResult],
    manifest: dict[str, object],
    config: dict[str, object],
) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    latency = latency_statistics(results)
    quality = quality_statistics(results)
    _json(output_dir / "manifest.json", manifest)
    # JSON is a valid YAML 1.2 document and avoids adding a parser dependency.
    _json(output_dir / "config.resolved.yaml", config)
    _json(output_dir / "latency_statistics.json", latency)
    _json(output_dir / "quality_statistics.json", quality)
    _json(
        output_dir / "resource_statistics.json",
        {"resource_metrics_available": False, "reason": "sampler_not_configured"},
    )
    write_csv(output_dir / "results.csv", results)
    write_markdown(
        output_dir / "summary.md",
        benchmark_id=benchmark_id,
        latency=latency,
        quality=quality,
        results=results,
        dirty=bool(manifest.get("working_tree_dirty")),
    )
    write_html(output_dir / "comparison.html", results)
    _write_subset(output_dir / "failures.jsonl", [r for r in results if r.error])
    _write_tool_calls(output_dir / "tool_calls.jsonl", results)
    _write_human_review(output_dir / "human_review.csv", results)
    if not (output_dir / "regression.json").exists():
        _json(output_dir / "regression.json", {"baseline": None, "status": "NOT_RUN"})


def _json(path: Path, value: object) -> None:
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2, default=str) + "\n",
        encoding="utf-8",
    )


def _write_subset(path: Path, results: list[BenchmarkResult]) -> None:
    with path.open("w", encoding="utf-8", newline="\n") as stream:
        for result in results:
            stream.write(result.model_dump_json() + "\n")


def _write_tool_calls(path: Path, results: list[BenchmarkResult]) -> None:
    with path.open("w", encoding="utf-8", newline="\n") as stream:
        for result in results:
            if result.tool_call.name:
                payload = {
                    "run_id": result.run_id,
                    "model": result.model.model_name,
                    "case_id": result.case_id,
                    **result.tool_call.model_dump(),
                }
                stream.write(json.dumps(payload, ensure_ascii=False) + "\n")


def _write_human_review(path: Path, results: list[BenchmarkResult]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=HUMAN_REVIEW_COLUMNS)
        writer.writeheader()
        for result in results:
            if not result.is_warmup:
                writer.writerow(
                    {
                        "run_id": result.run_id,
                        "model": result.model.model_name,
                        "case_id": result.case_id,
                    }
                )
