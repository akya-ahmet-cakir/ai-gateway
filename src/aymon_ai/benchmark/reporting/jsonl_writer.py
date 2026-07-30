import json
from pathlib import Path

from aymon_ai.benchmark.redaction import redact
from aymon_ai.benchmark.schemas.result import BenchmarkResult


def append_result(path: Path, result: BenchmarkResult, *, redact_enabled: bool = True) -> None:
    payload = result.model_dump(mode="json")
    if redact_enabled:
        payload = redact(payload, live=result.mode == "live")
    with path.open("a", encoding="utf-8", newline="\n") as stream:
        stream.write(json.dumps(payload, ensure_ascii=False) + "\n")
        stream.flush()


def load_results(path: Path) -> list[BenchmarkResult]:
    results: list[BenchmarkResult] = []
    with path.open(encoding="utf-8-sig") as stream:
        for line in stream:
            if line.strip():
                results.append(BenchmarkResult.model_validate_json(line))
    return results
