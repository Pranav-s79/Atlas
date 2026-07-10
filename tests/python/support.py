from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Sequence

ATLAS_ROOT = Path(__file__).resolve().parents[2]
GENERATED = ATLAS_ROOT / "tests" / "fixtures" / "synthetic" / "generated"


def process(
    command: Sequence[str],
    *,
    cwd: Path,
    input_text: str | None = None,
) -> subprocess.CompletedProcess[str]:
    environment = os.environ.copy()
    environment["PYTHONPATH"] = str(ATLAS_ROOT) + os.pathsep + environment.get(
        "PYTHONPATH", ""
    )
    return subprocess.run(
        list(command),
        cwd=cwd,
        input=input_text,
        text=True,
        capture_output=True,
        check=False,
        shell=False,
        env=environment,
    )


def atlas(
    arguments: Sequence[str],
    *,
    cwd: Path,
    input_text: str | None = None,
) -> subprocess.CompletedProcess[str]:
    return process(
        [sys.executable, "-m", "atlas_cli", *arguments],
        cwd=cwd,
        input_text=input_text,
    )


def git(arguments: Sequence[str], *, cwd: Path) -> subprocess.CompletedProcess[str]:
    return process(["git", *arguments], cwd=cwd)


class RepoTestCase(unittest.TestCase):
    temporary: tempfile.TemporaryDirectory[str]
    repo: Path

    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory(prefix="atlas native path with spaces ")
        self.repo = Path(self.temporary.name) / "fixture repo"
        self.repo.mkdir()
        self.assertEqual(git(["init", "-q"], cwd=self.repo).returncode, 0)
        self.assertEqual(
            git(["config", "user.email", "test@atlas.invalid"], cwd=self.repo).returncode,
            0,
        )
        self.assertEqual(
            git(["config", "user.name", "ATLAS Test"], cwd=self.repo).returncode,
            0,
        )
        (self.repo / "README.md").write_text("# Synthetic test repo\n", encoding="utf-8")
        self.assertEqual(git(["add", "README.md"], cwd=self.repo).returncode, 0)
        self.assertEqual(git(["commit", "-q", "-m", "initial"], cwd=self.repo).returncode, 0)

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def init_atlas(self) -> subprocess.CompletedProcess[str]:
        result = atlas(["init"], cwd=self.repo)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(git(["add", "-A"], cwd=self.repo).returncode, 0)
        self.assertEqual(
            git(["commit", "-q", "-m", "test harness: baseline ATLAS install"], cwd=self.repo).returncode,
            0,
        )
        return result

    def add_source_commit(self, path: str = "app.py") -> None:
        destination = self.repo / path
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text("print('initial')\n", encoding="utf-8")
        self.assertEqual(git(["add", path], cwd=self.repo).returncode, 0)
        self.assertEqual(git(["commit", "-q", "-m", "add source"], cwd=self.repo).returncode, 0)

    def copy_sessions(self, names: Sequence[str]) -> None:
        destination = self.repo / ".atlas" / "sessions"
        destination.mkdir(parents=True, exist_ok=True)
        for name in names:
            shutil.copy2(GENERATED / "sessions" / name, destination / name)
