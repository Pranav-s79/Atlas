#!/usr/bin/env sh
# Validates `atlas handoff` (v0.3): stub output with no session record,
# real output after atlas evidence, all required sections, 80-line cap,
# latest.md overwritten in place. No network, no dependencies.
#
# Usage: tests/test_handoff.sh [TMPDIR]
set -eu

HERE=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
ATLAS_ROOT=$(CDPATH= cd -- "$HERE/.." && pwd)

find_python() {
  for cand in python3 python py; do
    if command -v "$cand" >/dev/null 2>&1 && "$cand" --version >/dev/null 2>&1; then
      printf '%s\n' "$cand"; return 0
    fi
  done
  return 1
}
PY=$(find_python) || { echo "no working Python 3 found" >&2; exit 1; }

TMP="${1:-}"
if [ -z "$TMP" ]; then
  TMP=$(mktemp -d 2>/dev/null || printf '%s/atlas-handoff-test-%s' "${TMPDIR:-/tmp}" "$$")
fi
rm -rf "$TMP"
mkdir -p "$TMP"

fail=0

echo "-- set up repo + install --"
git init -q "$TMP"
( cd "$TMP" && git config user.email "test@test.local" && git config user.name "test" )
printf 'print("hi")\n' > "$TMP/app.py"
printf 'SECRET=do-not-leak-me\n' > "$TMP/.env"
( cd "$TMP" && git add app.py && git commit -q -m "init" )
sh "$ATLAS_ROOT/bin/atlas" install --recipe base --target "$TMP" >/tmp/atlas_handoff_install.log 2>&1 \
  || { cat /tmp/atlas_handoff_install.log; echo "FAIL: install failed" >&2; exit 1; }

HO="$TMP/.atlas/handoff/latest.md"

echo
echo "== handoff with no session record: stub, exit 0 =="
if sh "$ATLAS_ROOT/bin/atlas" handoff "$TMP" >/tmp/atlas_handoff_out.log 2>&1; then
  echo "PASS: handoff exits 0 on a cold repo"
else
  echo "FAIL: handoff failed on a cold repo" >&2
  fail=1
fi
if [ -f "$HO" ] && grep -q "(no session record found" "$HO"; then
  echo "PASS: stub handoff written with clear no-session message"
else
  echo "FAIL: stub handoff missing or lacks no-session message" >&2
  fail=1
fi

echo
echo "== handoff after evidence: real content =="
printf 'print("hi")\nprint("changed")\n' > "$TMP/app.py"
sh "$ATLAS_ROOT/bin/atlas" evidence "$TMP" --task "t1" --agent "codex" >/dev/null 2>&1
sh "$ATLAS_ROOT/bin/atlas" handoff "$TMP" --note "did the thing" >/dev/null 2>&1

for needle in "## Task" "## Agent" "## Completed" "## Files changed" \
              "## Evidence" "## Missing evidence" "## Known risks" \
              "## Next recommended task" "## Do not do next" "## Read first" \
              "## Useful commands" "## Continuation prompt" \
              "t1" "codex" "did the thing"; do
  if grep -q "$needle" "$HO"; then
    echo "PASS: handoff contains: $needle"
  else
    echo "FAIL: handoff missing: $needle" >&2
    fail=1
  fi
done

n_lines=$(wc -l < "$HO" | tr -d ' ')
if [ "$n_lines" -le 81 ]; then
  echo "PASS: handoff is $n_lines lines (cap 80 + optional truncation note)"
else
  echo "FAIL: handoff is $n_lines lines, exceeds the 80-line cap" >&2
  fail=1
fi

if grep -q "do-not-leak-me" "$HO"; then
  echo "FAIL: handoff leaked .env fixture content!" >&2
  fail=1
else
  echo "PASS: handoff does not include .env fixture content"
fi

echo
echo "== re-run overwrites latest.md (single pointer file) =="
sh "$ATLAS_ROOT/bin/atlas" handoff "$TMP" --note "second note" >/dev/null 2>&1
if grep -q "second note" "$HO" && ! grep -q "did the thing" "$HO"; then
  echo "PASS: latest.md fully overwritten on re-run"
else
  echo "FAIL: latest.md not overwritten cleanly" >&2
  fail=1
fi
n_files=$(find "$TMP/.atlas/handoff" -type f | wc -l | tr -d ' ')
if [ "$n_files" -eq 1 ]; then
  echo "PASS: handoff dir contains exactly latest.md"
else
  echo "FAIL: expected exactly 1 file in .atlas/handoff, found $n_files" >&2
  fail=1
fi

if [ "$fail" -ne 0 ]; then
  echo
  echo "test_handoff: FAILURES PRESENT" >&2
  exit 1
fi

echo
echo "test_handoff: ALL CHECKS PASSED"
