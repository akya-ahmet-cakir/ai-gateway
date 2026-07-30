from aymon_ai.benchmark.schemas.result import BenchmarkError


def completion_succeeded(error: BenchmarkError | None) -> bool:
    return error is None
