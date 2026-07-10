#!/usr/bin/env python3
"""Offline, isolated smoke for a non-editable ATLAS package install."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import venv
from pathlib import Path
from typing import Sequence

ROOT = Path(__file__).resolve().parent.parent


def run(command: Sequence[str], cwd: Path) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(
        list(command), cwd=cwd, text=True, capture_output=True, check=False, shell=False
    )
    if result.returncode != 0:
        print(result.stdout, end="", file=sys.stderr)
        print(result.stderr, end="", file=sys.stderr)
    return result


def main() -> int:
    # The venv below reuses this interpreter's build backend so the install
    # stays offline (--no-build-isolation). Python 3.12+ no longer bundles
    # setuptools with pip, so fail with instructions instead of letting pip
    # raise BackendUnavailable mid-build.
    try:
        import setuptools  # noqa: F401
    except ModuleNotFoundError:
        print(
            "package smoke: setuptools is not importable from this "
            "interpreter, and the offline --no-build-isolation install "
            "needs it. Run `python -m pip install setuptools` first.",
            file=sys.stderr,
        )
        return 2
    with tempfile.TemporaryDirectory(prefix="atlas package smoke ") as temporary:
        base = Path(temporary)
        environment = base / "venv"
        # Reuse the invoking interpreter's already-installed build backend.
        # Avoiding a private pip/setuptools copy keeps --no-build-isolation
        # genuinely offline while the installed ATLAS package stays isolated.
        venv.EnvBuilder(with_pip=False, system_site_packages=True).create(environment)
        python = environment / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        source = base / "source"
        shutil.copytree(
            ROOT,
            source,
            ignore=shutil.ignore_patterns(
                ".git", "__pycache__", "*.pyc", "build", "*.egg-info"
            ),
        )
        install = run(
            [
                str(python),
                "-m",
                "pip",
                "install",
                "--disable-pip-version-check",
                "--no-build-isolation",
                "--no-deps",
                str(source),
            ],
            cwd=base,
        )
        if install.returncode != 0:
            return install.returncode

        repo = base / "repo with spaces"
        repo.mkdir()
        for command in (
            ["git", "init", "-q"],
            ["git", "config", "user.email", "test@atlas.invalid"],
            ["git", "config", "user.name", "ATLAS Package Smoke"],
        ):
            if run(command, repo).returncode != 0:
                return 1
        (repo / "README.md").write_text("# package smoke\n", encoding="utf-8")
        if run(["git", "add", "README.md"], repo).returncode != 0:
            return 1
        if run(["git", "commit", "-q", "-m", "initial"], repo).returncode != 0:
            return 1

        if run([str(python), "-m", "atlas_cli", "--version"], repo).returncode != 0:
            return 1
        if run([str(python), "-m", "atlas_cli", "init"], repo).returncode != 0:
            return 1
        if not (repo / ".atlas" / "manifest.lock.json").is_file():
            print("package smoke: atlas init did not create the lock", file=sys.stderr)
            return 1
        uninstall = run(
            [str(python), "-m", "pip", "uninstall", "-y", "atlas-local"], repo
        )
        if uninstall.returncode != 0:
            return uninstall.returncode
        if not (repo / ".atlas" / "manifest.lock.json").is_file():
            print("package smoke: uninstall removed repo-local artifacts", file=sys.stderr)
            return 1
    print("package smoke: PASS (non-editable install, init, uninstall persistence)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
