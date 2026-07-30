from aymon_ai.benchmark.datasets.models import BenchmarkCase


def argument_matches(
    case: BenchmarkCase,
    actual_arguments: dict[str, object] | None,
) -> bool | None:
    if not case.expected.tool_required:
        return None
    if actual_arguments is None:
        return False
    expected = case.expected.arguments
    if case.expected.argument_match == "subset":
        return all(actual_arguments.get(key) == value for key, value in expected.items())
    return actual_arguments == expected
