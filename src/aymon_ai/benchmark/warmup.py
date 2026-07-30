from aymon_ai.benchmark.schemas.result import BenchmarkResult


def measured_results(results: list[BenchmarkResult]) -> list[BenchmarkResult]:
    return [result for result in results if not result.is_warmup]
