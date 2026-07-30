from pathlib import Path

from aymon_ai.benchmark.datasets.loader import load_dataset
from aymon_ai.benchmark.regression import compare_results
from aymon_ai.benchmark.runner import BenchmarkRunner, RunOptions
from aymon_ai.benchmark.schemas.report import QualityGates
from aymon_ai.providers.llm.fake import FakeLlm


async def test_two_model_runner_persists_reports(tmp_path: Path) -> None:
    dataset_path = Path(__file__).parents[2] / "evaluation" / "alarm_queries_v1.jsonl"
    output = tmp_path / "benchmark"
    runner = BenchmarkRunner(
        dataset=load_dataset(dataset_path),
        models=["fake-a", "fake-b"],
        provider_factory=FakeLlm,
        output_dir=output,
        options=RunOptions(
            repeat=1,
            warmup_runs=1,
            summary_mode="deterministic",
            randomize_case_order=False,
            case_ids={"alarm-tool-001", "negative-offset-001"},
        ),
        root=Path(__file__).parents[3],
    )

    results = await runner.run()

    assert len([result for result in results if not result.is_warmup]) == 4
    assert sum(result.quality.invalid_call for result in results) == 2
    for filename in [
        "manifest.json",
        "results.jsonl",
        "results.csv",
        "summary.md",
        "comparison.html",
        "failures.jsonl",
        "human_review.csv",
    ]:
        assert (output / filename).exists()

    resumed = BenchmarkRunner(
        dataset=load_dataset(dataset_path),
        models=["fake-a", "fake-b"],
        provider_factory=FakeLlm,
        output_dir=output,
        options=runner.options,
        root=Path(__file__).parents[3],
        resume=True,
    )
    resumed_results = await resumed.run()
    assert len(resumed_results) == len(results)

    comparison, gate = compare_results(
        output / "results.jsonl",
        output / "results.jsonl",
        QualityGates(
            minimum_tool_accuracy=0,
            minimum_argument_exact=0,
            maximum_invalid_call_rate=1,
            minimum_completion_rate=0,
        ),
    )
    assert comparison["fake-a"]["p95_regression_percent"] == 0
    assert gate.status == "PASS"
