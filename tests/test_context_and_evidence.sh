#!/usr/bin/env sh
# Validates `atlas context` and `atlas evidence` against a fresh temp repo
# with a real small diff. No network, no dependencies, no destructive
# commands.
#
# Usage: tests/test_context_and_evidence.sh [TMPDIR]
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
  TMP=$(mktemp -d 2>/dev/null || printf '%s/atlas-ctxev-test-%s' "${TMPDIR:-/tmp}" "$$")
fi
rm -rf "$TMP"
mkdir -p "$TMP"

fail=0

echo "-- set up a small real git repo with a risky-path + test-mapped diff --"
git init -q "$TMP"
( cd "$TMP" && git config user.email "test@test.local" && git config user.name "test" )
printf 'print("hi")\n' > "$TMP/app.py"
printf 'flask\n' > "$TMP/requirements.txt"
printf 'SECRET=do-not-leak-me\n' > "$TMP/.env"
( cd "$TMP" && git add app.py requirements.txt && git commit -q -m "init" )

echo "-- install Atlas into the repo --"
sh "$ATLAS_ROOT/bin/atlas" install --recipe base --target "$TMP" >/tmp/atlas_ctxev_install.log 2>&1 \
  || { cat /tmp/atlas_ctxev_install.log; echo "FAIL: install failed" >&2; exit 1; }

echo "-- make a small real diff (touches a risky path + a test-mapped path) --"
printf 'print("hi")\nprint("changed")\n' > "$TMP/app.py"
printf 'flask\nrequests\n' > "$TMP/requirements.txt"

echo
echo "== atlas context =="
sh "$ATLAS_ROOT/bin/atlas" context "$TMP" --task "verify context command" >/tmp/atlas_ctx_out.log 2>&1
CTX_FILE="$TMP/.atlas/context/atlas-context.md"
if [ ! -f "$CTX_FILE" ]; then
  echo "FAIL: $CTX_FILE was not created" >&2
  fail=1
else
  echo "PASS: context file created: $CTX_FILE"
fi

n_lines=$(wc -l < "$CTX_FILE" | tr -d ' ')
if [ "$n_lines" -gt 160 ]; then
  echo "FAIL: context output has $n_lines lines, expected a reasonable limit (~<=160)" >&2
  fail=1
else
  echo "PASS: context output is $n_lines lines (within reasonable limit)"
fi

if grep -q "verify context command" "$CTX_FILE"; then
  echo "PASS: context output includes the --task text"
else
  echo "FAIL: context output does not include the --task text" >&2
  fail=1
fi

if grep -q "Definition of done" "$CTX_FILE"; then
  echo "PASS: context output includes the Definition of done section (v0.3)"
else
  echo "FAIL: context output missing the Definition of done section" >&2
  fail=1
fi

if grep -q "Deliberately excluded" "$CTX_FILE"; then
  echo "PASS: context output includes the Deliberately excluded section (v0.3)"
else
  echo "FAIL: context output missing the Deliberately excluded section" >&2
  fail=1
fi

if grep -q "do-not-leak-me" "$CTX_FILE"; then
  echo "FAIL: context output leaked .env fixture content!" >&2
  fail=1
else
  echo "PASS: context output does not include .env fixture content"
fi

echo
echo "== atlas evidence =="
sh "$ATLAS_ROOT/bin/atlas" evidence "$TMP" --command "git push origin main" >/tmp/atlas_ev_out.log 2>&1
EV_FILE="$TMP/.atlas/evidence/evidence-latest.md"
if [ ! -f "$EV_FILE" ]; then
  echo "FAIL: $EV_FILE was not created" >&2
  fail=1
else
  echo "PASS: evidence file created: $EV_FILE"
fi

if grep -q "requirements.txt" "$EV_FILE" && grep -q "risk=medium" "$EV_FILE"; then
  echo "PASS: evidence mentions the risky path (requirements.txt) from risk-map.yml"
else
  echo "FAIL: evidence did not mention the expected risky path" >&2
  fail=1
fi

if grep -q "pytest -q" "$EV_FILE"; then
  echo "PASS: evidence suggests a test command (pytest -q) from test-map.yml"
else
  echo "FAIL: evidence did not suggest the expected test command" >&2
  fail=1
fi

if grep -q "do-not-leak-me" "$EV_FILE"; then
  echo "FAIL: evidence output leaked .env fixture content!" >&2
  fail=1
else
  echo "PASS: evidence output does not include .env fixture content"
fi

echo
echo "== guard can detect the evidence artifact =="
GUARD="$ATLAS_ROOT/layers/base/.atlas/scripts/guard_precommand.py"
if "$PY" "$GUARD" --command "git push origin main" --allow-gated --require-evidence --root "$TMP"; then
  echo "PASS: guard allows the gated push with fresh evidence + --require-evidence"
else
  echo "FAIL: guard blocked a push with fresh, matching evidence" >&2
  fail=1
fi

echo
echo "== guard still blocks a bare push with no evidence-aware flag at all =="
if "$PY" "$GUARD" --command "git push origin main" --root "$TMP"; then
  echo "FAIL: guard allowed a bare gated push with no override flag" >&2
  fail=1
else
  echo "PASS: guard still blocks a bare gated push"
fi

if [ "$fail" -ne 0 ]; then
  echo
  echo "test_context_and_evidence: FAILURES PRESENT" >&2
  exit 1
fi

echo
echo "test_context_and_evidence: ALL CHECKS PASSED"
