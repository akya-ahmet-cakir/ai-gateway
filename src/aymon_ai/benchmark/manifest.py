import hashlib
import json
import platform
import shutil
import subprocess  # nosec B404
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from aymon_ai.domain.tools import benchmark_tool_registry

# Manifest git calls use a resolved executable, fixed argv and no shell.


def sha256_file(path: Path) -> str | None:
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None


def hash_object(value: object) -> str:
    encoded = json.dumps(value, sort_keys=True, default=str).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def build_manifest(
    *,
    benchmark_id: str,
    name: str,
    dataset_path: Path,
    dataset_hash: str,
    fixture_identity: dict[str, str],
    config: dict[str, object],
    root: Path,
) -> dict[str, Any]:
    status = _git(root, "status", "--porcelain")
    changed_files = [line[3:] for line in status.splitlines() if len(line) > 3]
    return {
        "benchmark_id": benchmark_id,
        "benchmark_name": name,
        "started_at": datetime.now(UTC).isoformat(),
        "finished_at": None,
        "git_commit": _git(root, "rev-parse", "HEAD") or None,
        "working_tree_dirty": bool(status),
        "changed_files": changed_files,
        "diff_hash": hash_object(_git(root, "diff", "--binary")) if status else None,
        "python_version": sys.version,
        "os": platform.platform(),
        "package_lock_hash": sha256_file(root / "uv.lock"),
        "application_version": "0.1.0",
        "tool_schema_hash": hash_object(benchmark_tool_registry()),
        "dataset_path": str(dataset_path),
        "dataset_version": "1.0",
        "dataset_hash": dataset_hash,
        **fixture_identity,
        "benchmark_config_hash": hash_object(config),
        "config": config,
        "resource_metrics_available": False,
        "gpu": None,
        "redaction": True,
        "streaming_implemented": False,
        "ttft_reliable": False,
    }


def finish_manifest(manifest: dict[str, Any]) -> dict[str, Any]:
    return {**manifest, "finished_at": datetime.now(UTC).isoformat()}


def _git(root: Path, *arguments: str) -> str:
    git_executable = shutil.which("git")
    if git_executable is None:
        return ""
    try:
        process = subprocess.run(
            # Absolute executable and internal constant arguments only.
            [git_executable, *arguments],  # nosec B603
            cwd=root,
            capture_output=True,
            check=False,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=10,
        )
    except (OSError, subprocess.SubprocessError):
        return ""
    return process.stdout.rstrip() if process.returncode == 0 and process.stdout else ""
