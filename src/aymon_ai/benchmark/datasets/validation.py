from pathlib import Path

from .loader import LoadedDataset, load_dataset


def validate_dataset(path: str | Path) -> LoadedDataset:
    return load_dataset(path)
