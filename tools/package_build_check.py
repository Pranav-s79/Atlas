#!/usr/bin/env python3
"""Build the distributions and verify their contents and metadata.

Used by CI on every push and by the release workflow before publishing:

  python tools/package_build_check.py            # build into ./dist and verify
  python tools/package_build_check.py --outdir D # build elsewhere and verify

Checks:
  1. `python -m build` produces exactly one wheel and one sdist.
  2. The wheel carries the atlas_cli package and the full atlas_layer payload,
     including the dot-directories (.atlas/.claude/.codex/.agents) that
     `atlas init` copies into user repositories.
  3. No __pycache__/.pyc build artifacts leak into the wheel.
  4. No development trees (tests/, tools/) leak into the wheel.
  5. `twine check` accepts the metadata of both artifacts.

Requires the `build` and `twine` packages (CI installs them explicitly).
"""

from __future__ import annotations

import argparse
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

REQUIRED_WHEEL_FILES = (
    "atlas_cli/cli.py",
    "atlas_cli/installer.py",
    "atlas_cli/task.py",
    "atlas_cli/sessions.py",
    "atlas_layer/manifest.json",
    "atlas_layer/CLAUDE.md",
    "atlas_layer/AGENTS.md",
    "atlas_layer/.atlas/rules.yml",
    "atlas_layer/.atlas/risk-map.yml",
    "atlas_layer/.atlas/test-map.yml",
    "atlas_layer/.atlas/evals/verify.py",
    "atlas_layer/.atlas/scripts/atlas_evidence.py",
    "atlas_layer/.atlas/scripts/atlas_flow.py",
    "atlas_layer/.atlas/scripts/guard_precommand.py",
    "atlas_layer/.claude/settings.json",
    "atlas_layer/.codex/config.toml",
    "atlas_layer/.agents/skills/atlas-intake-repo/SKILL.md",
)

FORBIDDEN_WHEEL_PREFIXES = ("tests/", "tools/")


def run(command: list[str]) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(
        command, cwd=ROOT, text=True, capture_output=True, check=False
    )
    if result.returncode != 0:
        print(result.stdout, end="", file=sys.stderr)
        print(result.stderr, end="", file=sys.stderr)
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--outdir", default="dist", help="distribution output dir")
    args = parser.parse_args()
    outdir = (ROOT / args.outdir).resolve()

    build = run([sys.executable, "-m", "build", "--outdir", str(outdir)])
    if build.returncode != 0:
        print("package build check: FAIL (build)", file=sys.stderr)
        return 1

    wheels = sorted(outdir.glob("atlas_local-*.whl"))
    sdists = sorted(outdir.glob("atlas_local-*.tar.gz"))
    if len(wheels) != 1 or len(sdists) != 1:
        print(
            f"package build check: FAIL -- expected exactly one wheel and one "
            f"sdist in {outdir}, found {len(wheels)} wheel(s) and "
            f"{len(sdists)} sdist(s)",
            file=sys.stderr,
        )
        return 1

    names = zipfile.ZipFile(wheels[0]).namelist()
    problems: list[str] = []
    for required in REQUIRED_WHEEL_FILES:
        if required not in names:
            problems.append(f"missing from wheel: {required}")
    for name in names:
        if "__pycache__" in name or name.endswith(".pyc"):
            problems.append(f"build artifact leaked into wheel: {name}")
        if name.startswith(FORBIDDEN_WHEEL_PREFIXES):
            problems.append(f"development file leaked into wheel: {name}")
    if problems:
        for problem in problems:
            print(f"package build check: {problem}", file=sys.stderr)
        print("package build check: FAIL (wheel contents)", file=sys.stderr)
        return 1

    check = run(
        [sys.executable, "-m", "twine", "check", str(wheels[0]), str(sdists[0])]
    )
    if check.returncode != 0:
        print("package build check: FAIL (twine check)", file=sys.stderr)
        return 1

    print(
        f"package build check: PASS ({wheels[0].name}, {sdists[0].name}, "
        f"{len(names)} wheel files)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
