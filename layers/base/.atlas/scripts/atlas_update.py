#!/usr/bin/env python3
"""Atlas update check -- READ-ONLY reconciliation report.

Compares an installed repo against a source Atlas layer and reports: the
version delta (manifest.lock.json vs the layer's manifest.json), files the
layer would add, and files that differ (i.e. would be overwritten -- with a
backup -- by a reinstall). It writes NOTHING and changes NOTHING; applying
an update is exactly `atlas install --recipe base --target DIR`, which
backs up every overwritten file into .atlas/backups/<timestamp>/.

Exit codes: 0 = up to date, 1 = updates/differences found, 2 = error.

Usage:
  python atlas_update.py --source /path/to/atlas/layers/base [TARGET]
"""
import argparse
import filecmp
import json
import os
import sys


def layer_files(src):
    """Every file the installer would copy (mirrors install.sh's find)."""
    out = []
    for dirpath, dirnames, filenames in os.walk(src):
        dirnames[:] = [d for d in dirnames if d != "__pycache__"]
        for name in filenames:
            if name.endswith(".pyc"):
                continue
            full = os.path.join(dirpath, name)
            out.append(os.path.relpath(full, src).replace("\\", "/"))
    return sorted(out)


def layer_version(src):
    try:
        with open(os.path.join(src, "manifest.json"), encoding="utf-8") as fh:
            return json.load(fh).get("version", "0.0.0")
    except (OSError, ValueError):
        return None


def installed_version(target):
    path = os.path.join(target, ".atlas", "manifest.lock.json")
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        return None
    for layer in data.get("layers", []):
        if layer.get("name") == "base":
            return layer.get("version")
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("target", nargs="?", default=os.getcwd())
    ap.add_argument("--source", required=True,
                    help="path to the Atlas source layer (layers/base)")
    args = ap.parse_args()

    src = os.path.abspath(args.source)
    target = os.path.abspath(args.target)
    if not os.path.isdir(src) or not os.path.exists(
            os.path.join(src, "manifest.json")):
        print(f"atlas update: not a source layer: {src}", file=sys.stderr)
        return 2
    if not os.path.isdir(os.path.join(target, ".atlas")):
        print(f"atlas update: no Atlas install found at {target} "
              "(run: atlas install --recipe base)", file=sys.stderr)
        return 2

    src_version = layer_version(src)
    inst_version = installed_version(target)

    added, changed, same = [], [], 0
    for rel in layer_files(src):
        dest = os.path.join(target, rel)
        if not os.path.exists(dest):
            added.append(rel)
        elif filecmp.cmp(os.path.join(src, rel), dest, shallow=False):
            same += 1
        else:
            changed.append(rel)

    print(f"ATLAS UPDATE CHECK (read-only) -- {target}")
    print("=" * 68)
    print(f"  installed base layer: {inst_version or '(unknown -- lock file missing/unreadable)'}")
    print(f"  source layer:         {src_version or '(unknown)'}")
    print(f"  files identical:      {same}")
    print(f"  files layer would add ({len(added)}):")
    for rel in added[:15]:
        print(f"    + {rel}")
    if len(added) > 15:
        print(f"    ... (+{len(added) - 15} more)")
    print(f"  files that differ / would be overwritten with backup ({len(changed)}):")
    for rel in changed[:15]:
        print(f"    ~ {rel}")
    if len(changed) > 15:
        print(f"    ... (+{len(changed) - 15} more)")
    print("=" * 68)

    if not added and not changed:
        print("Up to date. Nothing to apply.")
        return 0

    print("This command changed NOTHING. To apply, run:")
    print(f"  atlas install --recipe base --target {target}")
    print("(overwritten files are backed up into .atlas/backups/<timestamp>/;")
    print(" diff a backup afterwards if you had local edits)")
    return 1


if __name__ == "__main__":
    sys.exit(main())
