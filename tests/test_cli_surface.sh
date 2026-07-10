#!/usr/bin/env sh
# v1.0 release-readiness check: the supported CLI remains explicit and small.
# This does not execute agent tooling or alter a target repository.
set -eu

HERE=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
ATLAS_ROOT=$(CDPATH= cd -- "$HERE/.." && pwd)

help=$(sh "$ATLAS_ROOT/bin/atlas" --help)
fail=0

for command in install verify list audit doctor context evidence handoff update start check done; do
  if printf '%s\n' "$help" | grep -q "${command}"; then
    echo "PASS: help lists atlas $command"
  else
    echo "FAIL: help omits atlas $command" >&2
    fail=1
  fi
done

if printf '%s\n' "$help" | grep -q "sessions"; then
  echo "FAIL: help exposes unsupported atlas sessions command" >&2
  fail=1
else
  echo "PASS: atlas sessions remains post-v1"
fi

if [ "$fail" -ne 0 ]; then
  echo "test_cli_surface: FAILURES PRESENT" >&2
  exit 1
fi

echo "test_cli_surface: ALL CHECKS PASSED"
