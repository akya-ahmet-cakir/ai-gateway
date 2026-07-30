from pathlib import Path

import pytest

from aymon_ai.benchmark.datasets.loader import DatasetValidationError, load_dataset


def test_versioned_dataset_has_40_unique_cases() -> None:
    path = Path(__file__).parents[2] / "evaluation" / "alarm_queries_v1.jsonl"
    dataset = load_dataset(path)

    assert len(dataset.cases) == 40
    assert len({case.id for case in dataset.cases}) == 40
    assert len(dataset.sha256) == 64


def test_duplicate_case_reports_line_number(tmp_path: Path) -> None:
    line = (
        '{"id":"same","schema_version":"1.0","category":"no_tool","message":"hello",'
        '"expected":{"tool_required":false},"fixture":{"id":"alarms-v1"}}'
    )
    path = tmp_path / "duplicate.jsonl"
    path.write_text(f"{line}\n{line}\n", encoding="utf-8")

    with pytest.raises(DatasetValidationError, match=r":2: duplicate case id"):
        load_dataset(path)
