import re

from aymon_ai.domain.models import AlarmArtifact


def response_is_grounded(text: str | None, artifact: AlarmArtifact | None) -> bool | None:
    if artifact is None or text is None:
        return None
    referenced_ids = set(re.findall(r"\balarm-\d{3}\b", text.casefold()))
    available_ids = {row.rid.casefold() for row in artifact.rows}
    return referenced_ids <= available_ids
