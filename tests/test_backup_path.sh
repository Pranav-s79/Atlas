#!/usr/bin/env sh
# Explicit backup-path validation.
#
# The manual messy-repo test (HIF Detection) had no pre-existing Atlas files,
# so it never actually exercised the backup-on-overwrite path. This script
# does, deterministically, in a throwaway temp repo:
#
#   1. create a temp repo
#   2. install once
#   3. install again (every Atlas-owned file now collides with itself)
#   4. assert a .atlas/backups/<timestamp>/ dir exists
#   5. assert at least one overwritten file was actually backed up
#      (byte-for-byte identical to the pre-overwrite content)
#   6. assert `atlas verify` still passes after the reinstall
#
# No destructive commands, no network, no dependency installs, no push.
#
# Usage: tests/test_backup_path.sh [TMPDIR]
#   TMPDIR defaults to a mktemp-created directory if not given.
set -eu

HERE=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
ATLAS_ROOT=$(CDPATH= cd -- "$HERE/.." && pwd)

# Find a Python that actually runs (Windows `python3` is often a Store stub).
find_python() {
  for cand in python3 python py; do
    if command -v "$cand" >/dev/null 2>&1 && "$cand" --version >/dev/null 2>&1; then
      printf '%s\n' "$cand"; return 0
    fi
  done
  echo "test_backup_path: no working Python 3 found" >&2
  return 1
}
PY=$(find_python) || exit 1

TMP="${1:-}"
if [ -z "$TMP" ]; then
  TMP=$(mktemp -d 2>/dev/null || printf '%s/atlas-backup-test-%s' "${TMPDIR:-/tmp}" "$$")
fi
rm -rf "$TMP"
mkdir -p "$TMP"

echo "test_backup_path: using temp repo $TMP"
git init -q "$TMP" 2>/dev/null || true

echo "-- first install --"
sh "$ATLAS_ROOT/bin/atlas" install --recipe base --target "$TMP" >/tmp/atlas_install_1.log 2>&1 \
  || { cat /tmp/atlas_install_1.log; echo "FAIL: first install failed" >&2; exit 1; }

# Record the content of one Atlas-owned file before the second install so we
# can prove the backup captured that exact content (not the new copy).
SENTINEL="$TMP/CLAUDE.md"
[ -f "$SENTINEL" ] || { echo "FAIL: expected $SENTINEL to exist after first install" >&2; exit 1; }
BEFORE_HASH=$("$PY" -c "import hashlib,sys; print(hashlib.sha256(open(sys.argv[1],'rb').read()).hexdigest())" "$SENTINEL")

echo "-- second install (every Atlas-owned file collides with itself) --"
sh "$ATLAS_ROOT/bin/atlas" install --recipe base --target "$TMP" >/tmp/atlas_install_2.log 2>&1 \
  || { cat /tmp/atlas_install_2.log; echo "FAIL: second install failed" >&2; exit 1; }

if ! grep -q "backup + overwrite:" /tmp/atlas_install_2.log; then
  echo "FAIL: second install produced no 'backup + overwrite:' lines" >&2
  cat /tmp/atlas_install_2.log >&2
  exit 1
fi
echo "PASS: second install logged backup + overwrite for at least one file"

BACKUP_DIR=$(find "$TMP/.atlas/backups" -mindepth 1 -maxdepth 1 -type d | sort | tail -n 1)
if [ -z "$BACKUP_DIR" ] || [ ! -d "$BACKUP_DIR" ]; then
  echo "FAIL: no .atlas/backups/<timestamp>/ directory found" >&2
  exit 1
fi
echo "PASS: backup directory exists: $BACKUP_DIR"

BACKED_UP_SENTINEL="$BACKUP_DIR/CLAUDE.md"
if [ ! -f "$BACKED_UP_SENTINEL" ]; then
  echo "FAIL: expected backed-up copy at $BACKED_UP_SENTINEL" >&2
  exit 1
fi
AFTER_HASH=$("$PY" -c "import hashlib,sys; print(hashlib.sha256(open(sys.argv[1],'rb').read()).hexdigest())" "$BACKED_UP_SENTINEL")
if [ "$BEFORE_HASH" != "$AFTER_HASH" ]; then
  echo "FAIL: backed-up file content does not match pre-overwrite content" >&2
  exit 1
fi
echo "PASS: backed-up file content matches the pre-overwrite original (sha256 $BEFORE_HASH)"

echo "-- atlas verify after reinstall --"
if ! sh "$ATLAS_ROOT/bin/atlas" verify "$TMP"; then
  echo "FAIL: atlas verify did not pass after reinstall" >&2
  exit 1
fi
echo "PASS: atlas verify passes after reinstall"

echo
echo "test_backup_path: ALL CHECKS PASSED ($TMP)"
