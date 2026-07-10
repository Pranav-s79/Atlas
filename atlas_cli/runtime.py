"""Shared process, path, and source-layer helpers for the native CLI."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from typing import Sequence


def layer_root() -> Path:
    override = os.environ.get("ATLAS_LAYER_ROOT")
    if override:
        path = Path(override).expanduser().resolve()
        if not (path / "manifest.json").is_file():
            raise RuntimeError(f"ATLAS_LAYER_ROOT is not a layer: {path}")
        return path

    source = Path(__file__).resolve().parent.parent / "layers" / "base"
    if (source / "manifest.json").is_file():
        return source

    import atlas_layer

    path = Path(next(iter(atlas_layer.__path__))).resolve()
    if not (path / "manifest.json").is_file():
        raise RuntimeError("packaged ATLAS base layer is unavailable")
    return path


def absolute_directory(value: str | os.PathLike[str] | None) -> Path:
    path = Path(value) if value is not None else Path.cwd()
    path = path.expanduser().resolve()
    if not path.is_dir():
        raise ValueError(f"not a directory: {path}")
    return path


def git_root(value: str | os.PathLike[str] | None = None) -> Path:
    directory = absolute_directory(value)
    result = run(["git", "rev-parse", "--show-toplevel"], cwd=directory)
    if result.returncode != 0:
        raise ValueError(f"not inside a Git repository: {directory}")
    return Path(result.stdout.strip()).resolve()


def run(
    command: Sequence[str],
    *,
    cwd: Path | None = None,
    input_text: str | None = None,
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        list(command),
        cwd=str(cwd) if cwd else None,
        input=input_text,
        text=True,
        capture_output=True,
        check=False,
        shell=False,
    )


def script_path(name: str) -> Path:
    path = layer_root() / ".atlas" / "scripts" / name
    if not path.is_file():
        raise RuntimeError(f"ATLAS script is missing from the base layer: {name}")
    return path


def execute_script(
    name: str,
    arguments: Sequence[str],
    *,
    cwd: Path,
    input_text: str | None = None,
) -> subprocess.CompletedProcess[str]:
    return run(
        [sys.executable, str(script_path(name)), *arguments],
        cwd=cwd,
        input_text=input_text,
    )


def print_process(result: subprocess.CompletedProcess[str]) -> None:
    if result.stdout:
        print(result.stdout, end="" if result.stdout.endswith("\n") else "\n")
    if result.stderr:
        print(
            result.stderr,
            end="" if result.stderr.endswith("\n") else "\n",
            file=sys.stderr,
        )
