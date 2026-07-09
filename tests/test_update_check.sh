#!/usr/bin/env sh
# Validates `atlas update` (v0.4): read-only reconciliation report.
# Up-to-date install -> exit 0; locally-edited or missing installed file ->
# exit 1 with the file listed; nothing on disk is modified by the check.
#
# Usage: tests/test_update_check.sh [TMPDIR]
set -eu

HERE=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
ATLAS_ROOT=$(CDPATH= cd -- "$HERE/.." && pwd)

TMP="${1:-}"
if [ -z "$TMP" ]; then
  TMP=$(mktemp -d 2>/dev/null || printf '%s/atlas-update-test-%s' "${TMPDIR:-/tmp}" "$$")
fi
rm -rf "$TMP"
mkdir -p "$TMP"

fail=0

echo "-- set up repo + install --"
git init -q "$TMP"
( cd "$TMP" && git config user.email "test@test.local" && git config user.name "test" )
printf 'print("hi")\n' > "$TMP/app.py"
( cd "$TMP" && git add app.py && git commit -q -m "init" )
sh "$ATLAS_ROOT/bin/atlas" install --recipe base --target "$TMP" >/tmp/atlas_update_install.log 2>&1 \
  || { cat /tmp/atlas_update_install.log; echo "FAIL: install failed" >&2; exit 1; }

echo
echo "== fresh install: up to date, exit 0 =="
if sh "$ATLAS_ROOT/bin/atlas" update "$TMP" >/tmp/atlas_update_out.log 2>&1; then
  echo "PASS: update check exits 0 on a fresh install"
else
  cat /tmp/atlas_update_out.log
  echo "FAIL: update check reported differences on a fresh install" >&2
  fail=1
fi
if grep -q "Up to date" /tmp/atlas_update_out.log; then
  echo "PASS: report says up to date"
else
  echo "FAIL: report does not say up to date" >&2
  fail=1
fi

echo
echo "== locally edited + deleted files: exit 1, files listed, nothing touched =="
printf '\n# local edit\n' >> "$TMP/CLAUDE.md"
rm "$TMP/.codex/hooks.json"
before_sum=$(cksum "$TMP/CLAUDE.md")
if sh "$ATLAS_ROOT/bin/atlas" update "$TMP" >/tmp/atlas_update_out2.log 2>&1; then
  echo "FAIL: update check exited 0 despite local differences" >&2
  fail=1
else
  echo "PASS: update check exits nonzero with local differences"
fi
if grep -q "~ CLAUDE.md" /tmp/atlas_update_out2.log; then
  echo "PASS: edited CLAUDE.md listed as differing"
else
  echo "FAIL: edited CLAUDE.md not listed" >&2
  fail=1
fi
if grep -q "+ .codex/hooks.json" /tmp/atlas_update_out2.log; then
  echo "PASS: deleted .codex/hooks.json listed as would-add"
else
  echo "FAIL: deleted .codex/hooks.json not listed" >&2
  fail=1
fi
after_sum=$(cksum "$TMP/CLAUDE.md")
if [ "$before_sum" = "$after_sum" ] && [ ! -e "$TMP/.codex/hooks.json" ]; then
  echo "PASS: update check is read-only (changed nothing)"
else
  echo "FAIL: update check modified the target repo!" >&2
  fail=1
fi

if [ "$fail" -ne 0 ]; then
  echo
  echo "test_update_check: FAILURES PRESENT" >&2
  exit 1
fi

echo
echo "test_update_check: ALL CHECKS PASSED"
