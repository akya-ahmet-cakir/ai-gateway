from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime
from time import perf_counter
from uuid import uuid4

from aymon_ai.application.ports import LlmPort, McpPort, ModelOutcome
from aymon_ai.benchmark.datasets.loader import LoadedDataset
from aymon_ai.benchmark.datasets.models import BenchmarkCase
from aymon_ai.benchmark.evaluators import (
    argument_matches,
    artifact_is_valid,
    response_is_grounded,
    tool_selection_is_correct,
)
from aymon_ai.benchmark.schemas.metrics import QualityMetrics, TimingMetrics
from aymon_ai.benchmark.schemas.result import (
    BenchmarkError,
    BenchmarkResult,
    ToolCallObservation,
)
from aymon_ai.domain.errors import GatewayError, InvalidToolArgumentsError
from aymon_ai.domain.models import AlarmArtifact
from aymon_ai.domain.policy import ToolPolicy, parse_tool_arguments

McpFactory = Callable[[str], McpPort]


class BenchmarkOrchestrator:
    """Agent-level benchmark path, intentionally independent from HTTP/SSE."""

    def __init__(
        self,
        *,
        benchmark_id: str,
        dataset: LoadedDataset,
        llm: LlmPort,
        mcp_factory: McpFactory,
        policy: ToolPolicy,
        mode: str,
        summary_mode: str,
    ) -> None:
        self.benchmark_id = benchmark_id
        self.dataset = dataset
        self.llm = llm
        self.mcp_factory = mcp_factory
        self.policy = policy
        self.mode = mode
        self.summary_mode = summary_mode

    async def run_case(
        self,
        case: BenchmarkCase,
        *,
        repeat_index: int,
        is_warmup: bool,
    ) -> BenchmarkResult:
        run_id = f"benchrun_{uuid4().hex}"
        started = perf_counter()
        planning_ms: float | None = None
        mcp_ms: float | None = None
        summary_ms: float | None = None
        planning: ModelOutcome | None = None
        summary: ModelOutcome | None = None
        artifact: AlarmArtifact | None = None
        response_text: str | None = None
        error: BenchmarkError | None = None
        observation = ToolCallObservation()

        try:
            stage_started = perf_counter()
            planning = await self.llm.plan_tool_call(case.message)
            planning_ms = _elapsed_ms(stage_started)
            response_text = planning.text
            tool_call = planning.tool_call
            if tool_call is not None:
                raw = tool_call.arguments
                try:
                    parsed = parse_tool_arguments(raw, tool_name=tool_call.name)
                except InvalidToolArgumentsError:
                    parsed = None
                observation = ToolCallObservation(
                    tool_call_id=tool_call.id,
                    name=tool_call.name,
                    actual_arguments_raw=raw,
                    actual_arguments_parsed=parsed,
                )
                normalized = self.policy.authorize(tool_call)
                normalized_dict = normalized.model_dump()
                observation.normalized_arguments = normalized_dict
                observation.defaulted_fields = sorted(
                    set(normalized_dict) - set(parsed or {})
                )
                mcp = self.mcp_factory(case.fixture.scenario)
                stage_started = perf_counter()
                query_result = await mcp.get_alarms(**normalized_dict)
                mcp_ms = _elapsed_ms(stage_started)
                artifact = AlarmArtifact(
                    rows=query_result.alarms,
                    total=query_result.total,
                    truncated=query_result.truncated,
                    offset=normalized.offset,
                    limit=normalized.limit,
                )
                if self.summary_mode == "deterministic":
                    response_text = _deterministic_summary(artifact)
                elif self.summary_mode == "none":
                    response_text = None
                else:
                    stage_started = perf_counter()
                    summary = await self.llm.generate_alarm_summary(
                        artifact.rows,
                        offset=artifact.offset,
                        limit=artifact.limit,
                        total=artifact.total,
                        truncated=artifact.truncated,
                    )
                    summary_ms = _elapsed_ms(stage_started)
                    response_text = summary.text
        except GatewayError as exc:
            error = _benchmark_error(exc)

        invalid_call = error is not None and error.code == InvalidToolArgumentsError.code
        quality = QualityMetrics(
            tool_selection_correct=tool_selection_is_correct(case, observation.name),
            argument_match=argument_matches(case, observation.actual_arguments_parsed),
            artifact_valid=artifact_is_valid(case, artifact),
            grounded=response_is_grounded(response_text, artifact),
            completed=error is None,
            invalid_call=invalid_call,
        )
        return BenchmarkResult(
            benchmark_id=self.benchmark_id,
            run_id=run_id,
            timestamp=datetime.now(UTC),
            execution="agent",
            mode=self.mode,  # type: ignore[arg-type]
            summary_mode=self.summary_mode,  # type: ignore[arg-type]
            model=self.llm.identity,
            dataset_hash=self.dataset.sha256,
            case_id=case.id,
            category=case.category,
            tags=case.tags,
            repeat_index=repeat_index,
            is_warmup=is_warmup,
            fixture_id=case.fixture.id,
            fixture_scenario=case.fixture.scenario,
            tool_call=observation,
            artifact=artifact,
            response_text=response_text,
            quality=quality,
            timings=TimingMetrics(
                planning_ms=planning_ms,
                mcp_ms=mcp_ms,
                summary_ms=summary_ms,
                end_to_end_ms=_elapsed_ms(started),
                ttft_ms=None,
            ),
            planning_invocation=planning.metrics if planning else None,
            summary_invocation=summary.metrics if summary else None,
            error=error,
        )


def _elapsed_ms(started: float) -> float:
    return round((perf_counter() - started) * 1000, 3)


def _benchmark_error(exc: GatewayError) -> BenchmarkError:
    details = exc.details
    duration_value = details.get("duration_ms")
    duration = (
        float(duration_value)
        if isinstance(duration_value, int | float) and not isinstance(duration_value, bool)
        else None
    )
    return BenchmarkError(
        code=exc.code,
        retryable=exc.retryable,
        stage=str(details.get("stage", "policy" if "TOOL" in exc.code else "agent")),
        provider_error_type=str(details["provider_error_type"])
        if details.get("provider_error_type") is not None
        else None,
        message_redacted=True,
        duration_ms=duration,
    )


def _deterministic_summary(artifact: AlarmArtifact) -> str:
    text = f"Toplam {artifact.total} aktif alarm bulundu."
    if artifact.truncated:
        text += f" {len(artifact.rows)} kayıt gösteriliyor."
    return text
