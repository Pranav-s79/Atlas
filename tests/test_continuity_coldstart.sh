#!/usr/bin/env sh
# Validates the v0.3 continuity chain end to end: Session A does work and
# ends with evidence + handoff; Session B cold-starts with only
# `atlas context` and must see the prior task, note, and handoff content.
# This simulates the artifact chain, not a live agent. No network.
#
# Usage: tests/test_continuity_coldstart.sh [TMPDIR]
set -eu

HERE=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
ATLAS_ROOT=$(CDPATH= cd -- "$HERE/.." && pwd)

TMP="${1:-}"
if [ -z "$TMP" ]; then
  TMP=$(mktemp -d 2>/dev/null || printf '%s/atlas-coldstart-test-%s' "${TMPDIR:-/tmp}" "$$")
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
sh "$ATLAS_ROOT/bin/atlas" install --recipe base --target "$TMP" >/tmp/atlas_coldstart_install.log 2>&1 \
  || { cat /tmp/atlas_coldstart_install.log; echo "FAIL: install failed" >&2; exit 1; }

echo
echo "== Session A: work -> evidence -> handoff =="
printf 'print("hi")\nprint("feature X")\n' > "$TMP/app.py"
sh "$ATLAS_ROOT/bin/atlas" evidence "$TMP" --task "add feature X" --agent "claude-code" >/dev/null 2>&1
sh "$ATLAS_ROOT/bin/atlas" handoff "$TMP" --note "implemented feature X" >/dev/null 2>&1

echo "== Session B: cold start with only atlas context =="
sh "$ATLAS_ROOT/bin/atlas" context "$TMP" --task "continue feature X" >/dev/null 2>&1
CTX="$TMP/.atlas/context/atlas-context.md"

if [ ! -f "$CTX" ]; then
  echo "FAIL: context file was not created" >&2
  exit 1
fi

for needle in "Latest handoff" "implemented feature X" "add feature X" \
              "Definition of done" "Deliberately excluded" "continue feature X"; do
  if grep -q "$needle" "$CTX"; then
    echo "PASS: cold-start Dossier contains: $needle"
  else
    echo "FAIL: cold-start Dossier missing: $needle" >&2
    fail=1
  fi
done

if grep -q "Continuity" "$TMP/AGENTS.md" && grep -q "Continuity" "$TMP/CLAUDE.md"; then
  echo "PASS: installed instruction indexes point at the continuity flow"
else
  echo "FAIL: AGENTS.md/CLAUDE.md missing the Continuity section" >&2
  fail=1
fi

if grep -q "do-not-leak-me" "$CTX"; then
  echo "FAIL: Dossier leaked .env fixture content!" >&2
  fail=1
else
  echo "PASS: Dossier does not include .env fixture content"
fi

if [ "$fail" -ne 0 ]; then
  echo
  echo "test_continuity_coldstart: FAILURES PRESENT" >&2
  exit 1
fi

echo
echo "test_continuity_coldstart: ALL CHECKS PASSED"
