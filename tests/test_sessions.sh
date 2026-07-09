#!/usr/bin/env sh
# Validates derived session records (v0.3): `atlas evidence` writes a
# schema-0.1 JSON record per run into .atlas/sessions/, append-only.
# No network, no dependencies, no destructive commands.
#
# Usage: tests/test_sessions.sh [TMPDIR]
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
  TMP=$(mktemp -d 2>/dev/null || printf '%s/atlas-sessions-test-%s' "${TMPDIR:-/tmp}" "$$")
fi
rm -rf "$TMP"
mkdir -p "$TMP"

fail=0

echo "-- set up a small real git repo with a test-mapped diff --"
git init -q "$TMP"
( cd "$TMP" && git config user.email "test@test.local" && git config user.name "test" )
printf 'print("hi")\n' > "$TMP/app.py"
printf 'SECRET=do-not-leak-me\n' > "$TMP/.env"
( cd "$TMP" && git add app.py && git commit -q -m "init" )

echo "-- install Atlas into the repo --"
sh "$ATLAS_ROOT/bin/atlas" install --recipe base --target "$TMP" >/tmp/atlas_sessions_install.log 2>&1 \
  || { cat /tmp/atlas_sessions_install.log; echo "FAIL: install failed" >&2; exit 1; }

printf 'print("hi")\nprint("changed")\n' > "$TMP/app.py"

echo
echo "== atlas evidence writes a session record =="
sh "$ATLAS_ROOT/bin/atlas" evidence "$TMP" --task "t1" --agent "claude-code" \
  >/tmp/atlas_sessions_out.log 2>&1 || { cat /tmp/atlas_sessions_out.log; fail=1; }

n_records=$(find "$TMP/.atlas/sessions" -name "*.json" 2>/dev/null | wc -l | tr -d ' ')
if [ "$n_records" -eq 1 ]; then
  echo "PASS: exactly one session record written"
else
  echo "FAIL: expected 1 session record, found $n_records" >&2
  fail=1
fi

RECORD=$(find "$TMP/.atlas/sessions" -name "*.json" | head -1)

if "$PY" -m json.tool "$RECORD" >/dev/null 2>&1; then
  echo "PASS: session record is valid JSON"
else
  echo "FAIL: session record does not parse as JSON" >&2
  fail=1
fi

for needle in '"schemaVersion": "0.1"' '"title": "t1"' '"name": "claude-code"' \
              '"adapter": "claude"' '"commitAfter": null' '"app.py"'; do
  if grep -q "$needle" "$RECORD"; then
    echo "PASS: record contains $needle"
  else
    echo "FAIL: record missing $needle" >&2
    fail=1
  fi
done

if grep -q "do-not-leak-me" "$RECORD"; then
  echo "FAIL: session record leaked .env fixture content!" >&2
  fail=1
else
  echo "PASS: session record does not include .env fixture content"
fi

echo
echo "== a second run appends a second record (append-only) =="
sh "$ATLAS_ROOT/bin/atlas" evidence "$TMP" --task "t2" >/dev/null 2>&1
n_records=$(find "$TMP/.atlas/sessions" -name "*.json" | wc -l | tr -d ' ')
if [ "$n_records" -eq 2 ]; then
  echo "PASS: second run produced a second, distinct record"
else
  echo "FAIL: expected 2 session records after second run, found $n_records" >&2
  fail=1
fi

echo
echo "== evidence artifact still written exactly as before =="
if [ -f "$TMP/.atlas/evidence/evidence-latest.md" ] \
   && grep -q "atlas-evidence-diff-sha256" "$TMP/.atlas/evidence/evidence-latest.md"; then
  echo "PASS: evidence artifact present with diff-hash marker"
else
  echo "FAIL: evidence artifact missing or missing diff-hash marker" >&2
  fail=1
fi

if [ "$fail" -ne 0 ]; then
  echo
  echo "test_sessions: FAILURES PRESENT" >&2
  exit 1
fi

echo
echo "test_sessions: ALL CHECKS PASSED"
