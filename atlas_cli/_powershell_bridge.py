"""Preserve exact PowerShell argument strings across native process quoting."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from atlas_cli.cli import main


def bridge() -> int:
    if len(sys.argv) != 2:
        print("atlas PowerShell bridge: expected an argument file", file=sys.stderr)
        return 2
    path = Path(sys.argv[1])
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        print(f"atlas PowerShell bridge: invalid argument file: {error}", file=sys.stderr)
        return 2
    if isinstance(value, str):
        arguments = [value]
    elif isinstance(value, list) and all(isinstance(item, str) for item in value):
        arguments = value
    else:
        print("atlas PowerShell bridge: arguments must be strings", file=sys.stderr)
        return 2
    return main(arguments)


if __name__ == "__main__":
    raise SystemExit(bridge())
