#!/usr/bin/env sh
# v0.7 evidence-auditor hardening: factual verification statuses, required
# test detection, deterministic claims, and porcelain-safe file classification.
# No network, dependencies, destructive commands, or test execution by Atlas.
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
  TMP=$(mktemp -d 2>/dev/null || printf '%s/atlas-evidence-auditor-%s' "${TMPDIR:-/tmp}" "$$")
fi
rm -rf "$TMP"
mkdir -p "$TMP"

fail=0
echo "-- set up a repo with two mapped test requirements and a renamed path --"
git init -q "$TMP"
( cd "$TMP" && git config user.email "test@test.local" && git config user.name "test" )
printf 'print("before")\n' > "$TMP/app.py"
printf 'test("before", () => {})\n' > "$TMP/widget.test.js"
printf 'print("rename me")\n' > "$TMP/old name.py"
( cd "$TMP" && git add -A && git commit -q -m "init" )
sh "$ATLAS_ROOT/bin/atlas" install --recipe base --target "$TMP" >/tmp/atlas_auditor_install.log 2>&1 \
  || { cat /tmp/atlas_auditor_install.log; exit 1; }
printf 'print("after")\n' > "$TMP/app.py"
printf 'test("after", () => {})\n' > "$TMP/widget.test.js"
git -C "$TMP" mv "old name.py" "renamed file.py"

EV="$TMP/.atlas/evidence/evidence-latest.md"

echo
echo "== no captured test output is missing evidence, not verification =="
sh "$ATLAS_ROOT/bin/atlas" evidence "$TMP" --claim tests-passed >/dev/null 2>&1
if grep -q "status: missing_evidence" "$EV" \
   && grep -q "test output was not supplied" "$EV" \
   && grep -q "tests-passed: unsupported" "$EV"; then
  echo "PASS: missing test output produces factual missing-evidence status"
else
  echo "FAIL: missing test output was not reported accurately" >&2
  fail=1
fi

echo
echo "== one recognized runner is only partially verified =="
printf 'collected 1 items\ntests/test_app.py . [100%%]\n= 1 passed in 0.01s =\n' \
  | sh "$ATLAS_ROOT/bin/atlas" evidence "$TMP" --claim tests-passed >/dev/null 2>&1
if grep -q "status: partially_verified" "$EV" \
   && grep -q 'detected test commands: `pytest -q`' "$EV" \
   && grep -q "required test not observed in captured output: npm test" "$EV" \
   && grep -q "tests-passed: unsupported" "$EV"; then
  echo "PASS: incomplete required-test evidence is partially verified"
else
  echo "FAIL: partial verification or unsupported claim reporting is wrong" >&2
  fail=1
fi

echo
echo "== all mapped runners with passing output are verified =="
printf 'collected 1 items\ntests/test_app.py . [100%%]\n= 1 passed in 0.01s =\nTests: 1 passed, 1 total\n' \
  | sh "$ATLAS_ROOT/bin/atlas" evidence "$TMP" --claim tests-passed >/dev/null 2>&1
if grep -q "status: verified" "$EV" \
   && grep -q 'detected test commands: `npm test`, `pytest -q`' "$EV" \
   && grep -q "tests-passed: supported" "$EV"; then
  echo "PASS: complete recognized evidence is verified"
else
  echo "FAIL: complete verification status or claim reporting is wrong" >&2
  fail=1
fi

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
assert record["tests"]["status"] == "verified"
assert record["evidence"]["status"] == "verified"
assert record["tests"]["detectedCommands"] == ["npm test", "pytest -q"]
assert any(item["path"] == "renamed file.py" and item["status"] == "renamed"
           for item in record["changedFiles"])

# Same-second evidence runs use -2/-3 suffixes. Test the production selector
# with a deterministic pair because lexical filename order puts -2 before .json.
sessions = os.path.join(root, ".atlas", "sessions")
base_name = "2099-01-01T00-00-00Z.json"
suffix_name = "2099-01-01T00-00-00Z-2.json"
older = json.loads(json.dumps(record))
older["evidence"]["status"] = "not_verified"
newer = json.loads(json.dumps(record))
with open(os.path.join(sessions, base_name), "w", encoding="utf-8") as handle:
    json.dump(older, handle)
with open(os.path.join(sessions, suffix_name), "w", encoding="utf-8") as handle:
    json.dump(newer, handle)

selected, selected_name = atlas_handoff.find_latest_session(root)
assert selected_name == suffix_name
assert selected["evidence"]["status"] == "verified"
PY
then
  echo "PASS: session selector preserves factual status, paths, and collision order"
else
  echo "FAIL: session selector lost v0.7 facts, changed-file classification, or collision order" >&2
  fail=1
fi

if [ "$fail" -ne 0 ]; then
  echo "test_evidence_auditor: FAILURES PRESENT" >&2
  exit 1
fi

echo "test_evidence_auditor: ALL CHECKS PASSED"
