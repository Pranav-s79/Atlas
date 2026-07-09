#!/usr/bin/env sh
# Validates the Atlas governance-file parser against known-good and
# known-bad fixtures. Valid fixtures must all parse; invalid fixtures must
# all fail with a clear, non-crashing error. No network, no dependencies.
#
# Usage: tests/test_governance_files.sh
set -eu

HERE=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
ATLAS_ROOT=$(CDPATH= cd -- "$HERE/.." && pwd)
PARSER="$ATLAS_ROOT/layers/base/.atlas/scripts/atlas_yaml_lite.py"

find_python() {
  for cand in python3 python py; do
    if command -v "$cand" >/dev/null 2>&1 && "$cand" --version >/dev/null 2>&1; then
      printf '%s\n' "$cand"; return 0
    fi
  done
  return 1
}
PY=$(find_python) || { echo "no working Python 3 found" >&2; exit 1; }

fail=0

echo "-- valid governance fixtures (expect all to parse) --"
for f in "$ATLAS_ROOT"/tests/fixtures/governance/valid/*.yml; do
  if "$PY" "$PARSER" "$f" >/dev/null 2>/tmp/atlas_gov_err.txt; then
    echo "PASS: $f parsed"
  else
    echo "FAIL: $f should have parsed but didn't:" >&2
    cat /tmp/atlas_gov_err.txt >&2
    fail=1
  fi
done

echo
echo "-- invalid governance fixtures (expect all to fail clearly) --"
for f in "$ATLAS_ROOT"/tests/fixtures/governance/invalid/*.yml; do
  if "$PY" "$PARSER" "$f" >/dev/null 2>/tmp/atlas_gov_err.txt; then
    echo "FAIL: $f should NOT have parsed, but it did" >&2
    fail=1
  else
    if grep -q "^INVALID:" /tmp/atlas_gov_err.txt; then
      echo "PASS: $f correctly rejected -- $(cat /tmp/atlas_gov_err.txt | head -1)"
    else
      echo "FAIL: $f was rejected but without a clear INVALID: message" >&2
      cat /tmp/atlas_gov_err.txt >&2
      fail=1
    fi
  fi
done

echo
echo "-- default layers/base governance files (must be valid, since they ship as fixtures too) --"
for f in "$ATLAS_ROOT"/layers/base/.atlas/rules.yml \
         "$ATLAS_ROOT"/layers/base/.atlas/risk-map.yml \
         "$ATLAS_ROOT"/layers/base/.atlas/test-map.yml; do
  if "$PY" "$PARSER" "$f" >/dev/null 2>/tmp/atlas_gov_err.txt; then
    echo "PASS: $f parsed"
  else
    echo "FAIL: shipped default $f failed to parse:" >&2
    cat /tmp/atlas_gov_err.txt >&2
    fail=1
  fi
done

echo
echo "-- atlas verify must confirm governance files exist and parse on a fresh install --"
TMP="${1:-}"
if [ -z "$TMP" ]; then
  TMP=$(mktemp -d 2>/dev/null || printf '%s/atlas-gov-test-%s' "${TMPDIR:-/tmp}" "$$")
fi
rm -rf "$TMP"
mkdir -p "$TMP"
git init -q "$TMP" 2>/dev/null || true
sh "$ATLAS_ROOT/bin/atlas" install --recipe base --target "$TMP" >/tmp/atlas_gov_install.log 2>&1 \
  || { cat /tmp/atlas_gov_install.log; echo "FAIL: install failed" >&2; fail=1; }
if ! grep -q "governance files exist and parse" /tmp/atlas_gov_install.log; then
  echo "FAIL: install's atlas verify run did not report the governance check" >&2
  fail=1
else
  echo "PASS: fresh install's atlas verify reports the governance check"
fi

if [ "$fail" -ne 0 ]; then
  echo
  echo "test_governance_files: FAILURES PRESENT" >&2
  exit 1
fi

echo
echo "test_governance_files: ALL CHECKS PASSED"
