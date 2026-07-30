import argparse
import asyncio
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

from aymon_ai.benchmark.datasets.loader import DatasetValidationError, load_dataset
from aymon_ai.benchmark.regression import compare_results
from aymon_ai.benchmark.runner import BenchmarkRunner, McpFactory, ProviderFactory, RunOptions
from aymon_ai.providers.llm import FakeLlm, OllamaLlm
from aymon_ai.providers.mcp import StreamableHttpMcpClient


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m aymon_ai.benchmark",
        description="AyMON repeatable LLM benchmark platform",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    validate = subparsers.add_parser("validate-dataset", help="Validate a JSONL dataset")
    validate.add_argument("--dataset", required=True, type=Path)

    run = subparsers.add_parser("run", help="Run model × case × repeat benchmark matrix")
    run.add_argument("--models", default="fake-deterministic-v1")
    run.add_argument("--provider", choices=["fake", "ollama"], default="fake")
    run.add_argument("--dataset", required=True, type=Path)
    run.add_argument("--mode", choices=["fixture", "live", "fake"], default="fixture")
    run.add_argument("--execution", choices=["agent", "gateway"], default="agent")
    run.add_argument("--repeat", type=int, default=3)
    run.add_argument("--warmup-runs", type=int, default=1)
    run.add_argument(
        "--summary-mode",
        choices=["llm", "deterministic", "none"],
        default="deterministic",
    )
    run.add_argument("--timeout-seconds", type=float, default=120)
    run.add_argument("--seed", type=int, default=42)
    run.add_argument("--concurrency", type=int, default=1)
    run.add_argument("--output-dir", type=Path)
    run.add_argument("--resume", type=Path)
    run.add_argument("--case", action="append", default=[])
    run.add_argument("--category", action="append", default=[])
    run.add_argument("--tag", action="append", default=[])
    run.add_argument("--model", action="append", default=[])
    run.add_argument("--fail-fast", action="store_true")
    run.add_argument("--no-randomize", action="store_true")
    run.add_argument("--ollama-base-url", default="http://127.0.0.1:11434")
    run.add_argument("--mcp-server-url")
    run.add_argument("--mcp-bearer-token", help=argparse.SUPPRESS)
    run.add_argument("--context-size", type=int, default=8192)
    run.add_argument("--temperature", type=float, default=0)
    run.add_argument("--name", default="aymon-alarm-baseline-v1")

    report = subparsers.add_parser("report", help="Compare results with an approved baseline")
    report.add_argument("--input", required=True, type=Path)
    report.add_argument("--baseline", required=True, type=Path)
    report.add_argument("--output", type=Path)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "validate-dataset":
            # The loader reads only the explicit local versioned JSONL path.
            dataset = load_dataset(args.dataset)  # nosec B615
            print(
                f"VALID: {len(dataset.cases)} cases, schema={dataset.schema_version}, "
                f"sha256={dataset.sha256}"
            )
            return 0
        if args.command == "report":
            comparison, gate = compare_results(args.input, args.baseline)
            payload = {
                "input": str(args.input),
                "baseline": str(args.baseline),
                "comparison": comparison,
                "gate": gate.model_dump(),
            }
            output = args.output or args.input.parent / "regression.json"
            output.write_text(
                json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            print(f"{gate.status}: {output}")
            return 2 if gate.status == "FAIL" else 0
        return asyncio.run(_run_command(args))
    except (DatasetValidationError, OSError, ValueError, RuntimeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


async def _run_command(args: argparse.Namespace) -> int:
    # The loader reads only the explicit local versioned JSONL path.
    dataset = load_dataset(args.dataset)  # nosec B615
    models = [item.strip() for item in args.models.split(",") if item.strip()]
    if args.model:
        requested = set(args.model)
        models = [model for model in models if model in requested]
    if not models:
        raise ValueError("En az bir model seçilmelidir.")
    output_dir = args.resume or args.output_dir or (
        Path("reports") / f"bench-{datetime.now(UTC):%Y%m%d-%H%M%S}"
    )
    options = RunOptions(
        name=args.name,
        mode=args.mode,
        execution=args.execution,
        repeat=args.repeat,
        warmup_runs=args.warmup_runs,
        timeout_seconds=args.timeout_seconds,
        randomize_case_order=not args.no_randomize,
        seed=args.seed,
        concurrency=args.concurrency,
        summary_mode=args.summary_mode,
        fail_fast=args.fail_fast,
        case_ids=set(args.case),
        categories=set(args.category),
        tags=set(args.tag),
    )
    if args.provider == "fake":
        def fake_provider_factory(model: str) -> FakeLlm:
            return FakeLlm(model)

        provider_factory: ProviderFactory = fake_provider_factory
    else:
        def ollama_provider_factory(model: str) -> OllamaLlm:
            return OllamaLlm(
                base_url=args.ollama_base_url,
                model=model,
                timeout_seconds=args.timeout_seconds,
                context_size=args.context_size,
                temperature=args.temperature,
            )

        provider_factory = ollama_provider_factory
    mcp_factory: McpFactory | None = None
    if args.mode == "live":
        if not args.mcp_server_url:
            raise ValueError("--mode live için --mcp-server-url zorunludur.")
        def mcp_factory(_scenario: str) -> StreamableHttpMcpClient:
            return StreamableHttpMcpClient(
                server_url=args.mcp_server_url,
                bearer_token=args.mcp_bearer_token,
                timeout_seconds=args.timeout_seconds,
            )
    runner = BenchmarkRunner(
        dataset=dataset,
        models=models,
        provider_factory=provider_factory,
        output_dir=output_dir,
        options=options,
        mcp_factory=mcp_factory,
        resume=args.resume is not None,
    )
    results = await runner.run()
    measured = [result for result in results if not result.is_warmup]
    failures = sum(result.error is not None for result in measured)
    print(
        f"COMPLETE: {len(measured)} measured runs, {failures} failures, "
        f"results={output_dir / 'results.jsonl'}"
    )
    return 0
