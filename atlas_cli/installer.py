"""Authoritative cross-platform copy-only ATLAS installer."""

from __future__ import annotations

import datetime as dt
import json
import shutil
import sys
from pathlib import Path

from atlas_cli import runtime


def _source_files(source: Path) -> list[Path]:
    return sorted(
        (
            path
            for path in source.rglob("*")
            if path.is_file()
            and "__pycache__" not in path.parts
            and path.suffix != ".pyc"
        ),
        key=lambda path: path.relative_to(source).as_posix(),
    )


def _stamp() -> str:
    return dt.datetime.now().strftime("%Y%m%d-%H%M%S")


def install(target: Path, recipe: str = "base") -> int:
    if recipe != "base":
        print(
            f"atlas install: only --recipe base is supported (got {recipe!r})",
            file=sys.stderr,
        )
        return 2
    if not target.is_dir():
        print(f"atlas install: target directory not found: {target}", file=sys.stderr)
        return 2

    source = runtime.layer_root()
    stamp = _stamp()
    backup_rel = Path(".atlas") / "backups" / stamp
    backup_root = target / backup_rel

    print("Atlas install")
    print(f"  source: {source}")
    print(f"  target: {target}")
    print(f"  recipe: {recipe}")
    print("  policy: copy-only, no sudo, no global installs, no API keys, no MCP")
    print()

    for source_file in _source_files(source):
        relative = source_file.relative_to(source)
        destination = target / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        if destination.exists():
            backup = backup_root / relative
            backup.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(destination, backup)
            print(f"  backup + overwrite: {relative.as_posix()}")
        else:
            print(f"  copy: {relative.as_posix()}")
        shutil.copy2(source_file, destination)

    with (source / "manifest.json").open(encoding="utf-8") as handle:
        version = str(json.load(handle).get("version", "0.0.0"))
    lock = {
        "atlasLockVersion": "1",
        "recipe": recipe,
        "layers": [{"name": "base", "version": version}],
        "installedAt": stamp,
        "policy": {
            "copyOnly": True,
            "symlinks": False,
            "globalInstalls": False,
            "apiKeys": False,
            "mcp": False,
            "dependencyInstalls": False,
        },
        "backupDir": backup_rel.as_posix(),
    }
    lock_path = target / ".atlas" / "manifest.lock.json"
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    with lock_path.open("w", encoding="utf-8", newline="\n") as handle:
        json.dump(lock, handle, indent=2)
        handle.write("\n")
    print("\n  wrote: .atlas/manifest.lock.json")
    print("\nRunning setup evals (atlas verify)...\n")

    verify = runtime.run(
        [sys.executable, str(target / ".atlas" / "evals" / "verify.py"), str(target)],
        cwd=target,
    )
    runtime.print_process(verify)
    if verify.returncode != 0:
        print(
            "atlas install: setup evals reported failures (see above).",
            file=sys.stderr,
        )
        return 1
    print("\nAtlas base installed. Audit it: docs/atlas/audit.md")
    return 0
