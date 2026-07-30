from typing import Protocol

from aymon_ai.benchmark.datasets.models import BenchmarkCase


class Evaluator(Protocol):
    def __call__(self, case: BenchmarkCase, actual: object) -> bool | None: ...
