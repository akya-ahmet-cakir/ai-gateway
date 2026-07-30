from aymon_ai.benchmark.datasets.models import BenchmarkCase
from aymon_ai.domain.models import AlarmArtifact


def artifact_is_valid(
    case: BenchmarkCase,
    artifact: AlarmArtifact | None,
) -> bool | None:
    if not case.expected.tool_required or case.expected.policy_decision != "allow":
        return None
    if case.fixture.scenario in {"timeout", "invalid_schema", "transport_error"}:
        return artifact is None
    if artifact is None or artifact.type != case.expected.artifact_type:
        return False
    if len(artifact.rows) > artifact.limit or artifact.total < len(artifact.rows):
        return False
    expected_truncated = artifact.offset + len(artifact.rows) < artifact.total
    return artifact.truncated == expected_truncated
