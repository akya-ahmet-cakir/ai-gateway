import asyncio
import random
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal, cast
from uuid import uuid4

from aymon_ai.application.ports import LlmPort, McpPort
from aymon_ai.benchmark.datasets.loader import LoadedDataset
from aymon_ai.benchmark.datasets.models import BenchmarkCase
from aymon_ai.benchmark.manifest import build_manifest, finish_manifest
from aymon_ai.benchmark.orchestration import BenchmarkOrchestrator
from aymon_ai.benchmark.providers.fixture_mcp import FixtureMcpProvider, FixtureScenario
from aymon_ai.benchmark.reporting import write_reports
from aymon_ai.benchmark.reporting.jsonl_writer import append_result, load_results
from aymon_ai.benchmark.schemas.metrics import QualityMetrics, TimingMetrics
from aymon_ai.benchmark.schemas.result import (
    BenchmarkError,
    BenchmarkResult,
    ToolCallObservation,
)
from aymon_ai.domain.policy import ToolPolicy

ProviderFactory = Callable[[str], LlmPort]
McpFactory = Callable[[str], McpPort]


@dataclass
class RunOptions:
    name: str = "aymon-alarm-baseline-v1"
    mode: Literal["fixture", "live", "fake"] = "fixture"
    execution: Literal["agent", "gateway"] = "agent"
    repeat: int = 3
    warmup_runs: int = 1
    timeout_seconds: float = 120
    randomize_case_order: bool = True
    seed: int = 42
    concurrency: int = 1
    summary_mode: Literal["llm", "deterministic", "none"] = "llm"
    fail_fast: bool = False
    redact: bool = True
    case_ids: set[str] = field(default_factory=set)
    categories: set[str] = field(default_factory=set)
    tags: set[str] = field(default_factory=set)


class BenchmarkRunner:
    def __init__(
        self,
        *,
        dataset: LoadedDataset,
        models: list[str],
        provider_factory: ProviderFactory,
        output_dir: Path,
        options: RunOptions,
        mcp_factory: McpFactory | None = None,
        root: Path | None = None,
        resume: bool = False,
    ) -> None:
        if options.concurrency != 1:
            raise ValueError("V1 yalnız concurrency=1 destekler.")
        if options.execution != "agent":
            raise ValueError("Gateway E2E runner henüz uygulanmadı; execution=agent kullanın.")
        self.dataset = dataset
        self.models = models
        self.provider_factory = provider_factory
        self.output_dir = output_dir
        self.options = options
        self.mcp_factory = mcp_factory or (
            lambda scenario: FixtureMcpProvider(scenario=cast(FixtureScenario, scenario))
        )
        self.root = root or Path.cwd()
        self.resume = resume
        self.benchmark_id = (
            output_dir.name
            if resume
            else f"bench_{datetime.now(UTC):%Y%m%d_%H%M%S}_{uuid4().hex[:8]}"
        )

    async def run(self) -> list[BenchmarkResult]:
        self.output_dir.mkdir(parents=True, exist_ok=True)
        result_path = self.output_dir / "results.jsonl"
        if result_path.exists() and not self.resume:
            raise FileExistsError(
                f"{result_path} zaten var; üzerine yazmak yerine --resume kullanın."
            )
        prior_results = load_results(result_path) if self.resume and result_path.exists() else []
        completed_keys = {_result_key(result) for result in prior_results}
        results = list(prior_results)
        cases = self._selected_cases()
        if not cases:
            raise ValueError("Filtrelerden sonra benchmark case kalmadı.")
        fixture_identity = FixtureMcpProvider().identity
        config = self._resolved_config()
        manifest = build_manifest(
            benchmark_id=self.benchmark_id,
            name=self.options.name,
            dataset_path=self.dataset.path,
            dataset_hash=self.dataset.sha256,
            fixture_identity=fixture_identity,
            config=config,
            root=self.root,
        )
        write_reports(
            self.output_dir,
            benchmark_id=self.benchmark_id,
            results=results,
            manifest=manifest,
            config=config,
        )
        for model_name in self.models:
            llm = self.provider_factory(model_name)
            orchestrator = BenchmarkOrchestrator(
                benchmark_id=self.benchmark_id,
                dataset=self.dataset,
                llm=llm,
                mcp_factory=self.mcp_factory,
                policy=ToolPolicy(),
                mode=self.options.mode,
                summary_mode=self.options.summary_mode,
            )
            try:
                warmup_case = next(
                    (case for case in cases if case.fixture.scenario == "success"),
                    cases[0],
                )
                for warmup_index in range(self.options.warmup_runs):
                    key = (model_name, warmup_case.id, warmup_index, True)
                    if key not in completed_keys:
                        result = await self._run_with_timeout(
                            orchestrator,
                            warmup_case,
                            repeat_index=warmup_index,
                            is_warmup=True,
                        )
                        append_result(result_path, result, redact_enabled=self.options.redact)
                        results.append(result)
                        if self.options.fail_fast and result.error:
                            raise RuntimeError(f"Fail-fast: {result.error.code}")
                for case in cases:
                    for repeat_index in range(self.options.repeat):
                        key = (model_name, case.id, repeat_index, False)
                        if key in completed_keys:
                            continue
                        result = await self._run_with_timeout(
                            orchestrator,
                            case,
                            repeat_index=repeat_index,
                            is_warmup=False,
                        )
                        append_result(result_path, result, redact_enabled=self.options.redact)
                        results.append(result)
                        if self.options.fail_fast and result.error:
                            raise RuntimeError(f"Fail-fast: {result.error.code}")
            finally:
                await llm.aclose()
        manifest = finish_manifest(manifest)
        write_reports(
            self.output_dir,
            benchmark_id=self.benchmark_id,
            results=results,
            manifest=manifest,
            config=config,
        )
        return results

    async def _run_with_timeout(
        self,
        orchestrator: BenchmarkOrchestrator,
        case: BenchmarkCase,
        *,
        repeat_index: int,
        is_warmup: bool,
    ) -> BenchmarkResult:
        try:
            return await asyncio.wait_for(
                orchestrator.run_case(
                    case,
                    repeat_index=repeat_index,
                    is_warmup=is_warmup,
                ),
                timeout=self.options.timeout_seconds,
            )
        except TimeoutError:
            return _timeout_result(
                benchmark_id=self.benchmark_id,
                dataset=self.dataset,
                llm=orchestrator.llm,
                case=case,
                repeat_index=repeat_index,
                is_warmup=is_warmup,
                mode=self.options.mode,
                summary_mode=self.options.summary_mode,
                timeout_seconds=self.options.timeout_seconds,
            )

    def _selected_cases(self) -> list[BenchmarkCase]:
        cases = [
            case
            for case in self.dataset.cases
            if (not self.options.case_ids or case.id in self.options.case_ids)
            and (not self.options.categories or case.category in self.options.categories)
            and (not self.options.tags or self.options.tags.intersection(case.tags))
        ]
        if self.options.randomize_case_order:
            # Seeded pseudo-randomness is for reproducible ordering, not security.
            random.Random(self.options.seed).shuffle(cases)  # nosec B311
        return cases

    def _resolved_config(self) -> dict[str, object]:
        return {
            "name": self.options.name,
            "mode": self.options.mode,
            "execution": self.options.execution,
            "models": self.models,
            "repeat": self.options.repeat,
            "warmup_runs": self.options.warmup_runs,
            "timeout_seconds": self.options.timeout_seconds,
            "randomize_case_order": self.options.randomize_case_order,
            "seed": self.options.seed,
            "concurrency": self.options.concurrency,
            "summary_mode": self.options.summary_mode,
            "redact": self.options.redact,
        }


def _result_key(result: BenchmarkResult) -> tuple[str, str, int, bool]:
    return (
        result.model.model_name,
        result.case_id,
        result.repeat_index,
        result.is_warmup,
    )


def _timeout_result(
    *,
    benchmark_id: str,
    dataset: LoadedDataset,
    llm: LlmPort,
    case: BenchmarkCase,
    repeat_index: int,
    is_warmup: bool,
    mode: Literal["fixture", "live", "fake"],
    summary_mode: Literal["llm", "deterministic", "none"],
    timeout_seconds: float,
) -> BenchmarkResult:
    return BenchmarkResult(
        benchmark_id=benchmark_id,
        run_id=f"benchrun_{uuid4().hex}",
        timestamp=datetime.now(UTC),
        execution="agent",
        mode=mode,
        summary_mode=summary_mode,
        model=llm.identity,
        dataset_hash=dataset.sha256,
        case_id=case.id,
        category=case.category,
        tags=case.tags,
        repeat_index=repeat_index,
        is_warmup=is_warmup,
        fixture_id=case.fixture.id,
        fixture_scenario=case.fixture.scenario,
        tool_call=ToolCallObservation(),
        quality=QualityMetrics(
            tool_selection_correct=not case.expected.tool_required,
            argument_match=False if case.expected.tool_required else None,
            completed=False,
        ),
        timings=TimingMetrics(end_to_end_ms=timeout_seconds * 1000, ttft_ms=None),
        error=BenchmarkError(
            code="BENCHMARK_TIMEOUT",
            retryable=True,
            stage="benchmark",
            provider_error_type="asyncio.TimeoutError",
            duration_ms=timeout_seconds * 1000,
        ),
    )
