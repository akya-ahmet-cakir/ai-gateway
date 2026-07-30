from aymon_ai.benchmark.datasets.models import BenchmarkCase


def tool_selection_is_correct(case: BenchmarkCase, actual_tool_name: str | None) -> bool:
    if not case.expected.tool_required:
        return actual_tool_name is None
    return actual_tool_name == case.expected.tool_name
