import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

from pydantic import ValidationError

from .models import BenchmarkCase


class DatasetValidationError(ValueError):
    pass


@dataclass(frozen=True)
class LoadedDataset:
    path: Path
    cases: list[BenchmarkCase]
    sha256: str
    schema_version: str = "1.0"


def load_dataset(
    path: str | Path,
    *,
    fixture_ids: set[str] | None = None,
) -> LoadedDataset:
    dataset_path = Path(path)
    raw = dataset_path.read_bytes()
    allowed_fixtures = fixture_ids or {"alarms-v1"}
    cases: list[BenchmarkCase] = []
    seen: set[str] = set()
    for line_number, raw_line in enumerate(raw.decode("utf-8-sig").splitlines(), start=1):
        line = raw_line.strip()
        if not line:
            continue
        try:
            payload = json.loads(line)
        except json.JSONDecodeError as exc:
            raise DatasetValidationError(
                f"{dataset_path}:{line_number}: geçersiz JSON: {exc.msg}"
            ) from exc
        try:
            case = BenchmarkCase.model_validate(payload)
        except ValidationError as exc:
            raise DatasetValidationError(
                f"{dataset_path}:{line_number}: schema hatası: {exc}"
            ) from exc
        if case.id in seen:
            raise DatasetValidationError(
                f"{dataset_path}:{line_number}: duplicate case id: {case.id}"
            )
        if case.fixture.id not in allowed_fixtures:
            raise DatasetValidationError(
                f"{dataset_path}:{line_number}: bilinmeyen fixture id: {case.fixture.id}"
            )
        seen.add(case.id)
        cases.append(case)
    if not cases:
        raise DatasetValidationError(f"{dataset_path}: dataset boş")
    return LoadedDataset(
        path=dataset_path,
        cases=cases,
        sha256=hashlib.sha256(raw).hexdigest(),
    )
