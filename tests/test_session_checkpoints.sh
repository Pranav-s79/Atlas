#!/usr/bin/env sh
# Validates manual session-limit checkpoints: factual in-progress session
# records, atomic handoff replacement, and a Claude -> Codex cold start.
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

TMP="${1:-$(mktemp -d)}"
rm -rf "$TMP"
mkdir -p "$TMP"
git init -q "$TMP"
( cd "$TMP" && git config user.email "test@test.local" && git config user.name "test" )
printf 'print("base")\n' > "$TMP/app.py"
printf 'SECRET=do-not-leak-me\n' > "$TMP/.env"
( cd "$TMP" && git add app.py && git commit -q -m "init" )

sh "$ATLAS_ROOT/bin/atlas" install --recipe base --target "$TMP" \
  >/tmp/atlas_checkpoint_install.log 2>&1 \
  || { cat /tmp/atlas_checkpoint_install.log; exit 1; }

printf 'print("base")\nprint("in progress")\n' > "$TMP/app.py"
sh "$ATLAS_ROOT/bin/atlas" evidence "$TMP" --task "older evidence" \
  >/dev/null 2>&1

HO="$TMP/.atlas/handoff/latest.md"
sh "$ATLAS_ROOT/bin/atlas" handoff "$TMP" --checkpoint \
  --task "finish rate limiting" --agent "Claude Code" \
  --note "paused near the session limit after middleware wiring" \
  >/tmp/atlas_checkpoint.log 2>&1

fail=0
if "$PY" - "$TMP" <<'PY'
import json
import os
import sys

root = sys.argv[1]
scripts = os.path.join(root, ".atlas", "scripts")
sys.path.insert(0, scripts)
import atlas_handoff

record, name = atlas_handoff.find_latest_session(root)
assert record is not None
assert record["recordType"] == "checkpoint"
assert record["task"]["title"] == "finish rate limiting"
assert record["agent"]["adapter"] == "claude"
assert record["evidence"]["status"] == "missing_evidence"
assert record["evidence"]["reportPath"] is None
assert "pytest -q" in record["tests"]["missing"]
PY
then
  echo "PASS: checkpoint session is factual and explicitly non-verifying"
else
  echo "FAIL: checkpoint session fields are incorrect" >&2
  fail=1
fi

for needle in "record type: checkpoint" "finish rate limiting" \
              "paused near the session limit" "not generated for this checkpoint" \
              "progress snapshot"; do
  if grep -q "$needle" "$HO"; then
    echo "PASS: checkpoint handoff contains $needle"
  else
    echo "FAIL: checkpoint handoff missing $needle" >&2
    fail=1
  fi
done
if grep -q "do-not-leak-me" "$HO"; then
  echo "FAIL: checkpoint handoff leaked secret fixture content" >&2
  fail=1
else
  echo "PASS: checkpoint handoff excludes secret fixture content"
fi

sh "$ATLAS_ROOT/bin/atlas" context "$TMP" --task "resume rate limiting in Codex" \
  >/dev/null 2>&1
CTX="$TMP/.atlas/context/atlas-context.md"
if grep -q "finish rate limiting" "$CTX" \
   && grep -q "record type: checkpoint" "$CTX"; then
  echo "PASS: Codex cold-start Dossier receives the Claude checkpoint"
else
  echo "FAIL: Dossier did not embed the checkpoint handoff" >&2
  fail=1
fi

sh "$ATLAS_ROOT/bin/atlas" handoff "$TMP" --checkpoint \
  --task "finish rate limiting" --agent "Codex" --note "resumed and paused again" \
  >/dev/null 2>&1
n_records=$(find "$TMP/.atlas/sessions" -name '*.json' | wc -l | tr -d ' ')
if [ "$n_records" -ge 3 ] && grep -q "resumed and paused again" "$HO"; then
  echo "PASS: repeated checkpoints append history and replace latest handoff"
else
  echo "FAIL: repeated checkpoint did not preserve history or latest pointer" >&2
  fail=1
fi

if sh "$ATLAS_ROOT/bin/atlas" handoff "$TMP" --task "invalid" >/dev/null 2>&1; then
  echo "FAIL: handoff accepted --task without --checkpoint" >&2
  fail=1
else
  echo "PASS: checkpoint-only flags reject accidental normal handoff use"
fi

if find "$TMP/.atlas/handoff" -name '.latest-*.tmp' | grep -q .; then
  echo "FAIL: interrupted-write temporary handoff file remained" >&2
  fail=1
else
  echo "PASS: handoff replacement leaves no temporary file"
fi

if [ "$fail" -ne 0 ]; then
  echo "test_session_checkpoints: FAILURES PRESENT" >&2
  exit 1
fi

echo "test_session_checkpoints: ALL CHECKS PASSED"
