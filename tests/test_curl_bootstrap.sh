#!/usr/bin/env sh
# Validates the remote-bootstrap path without network access by placing a
# deterministic curl stub first on PATH. The bootstrap must extract an Atlas
# archive and invoke the existing copy-only installer.
set -eu

HERE=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
ATLAS_ROOT=$(CDPATH= cd -- "$HERE/.." && pwd)
TMP="${1:-$(mktemp -d)}"
rm -rf "$TMP"
mkdir -p "$TMP/bin" "$TMP/target"

ARCHIVE_DIR=$(mktemp -d)
trap 'rm -rf "$ARCHIVE_DIR"' EXIT HUP INT TERM
ARCHIVE="$ARCHIVE_DIR/atlas.tar.gz"
SOURCE_PARENT=$(dirname -- "$ATLAS_ROOT")
SOURCE_NAME=$(basename -- "$ATLAS_ROOT")
tar -czf "$ARCHIVE" -C "$SOURCE_PARENT" "$SOURCE_NAME"

cat > "$TMP/bin/curl" <<'EOF'
#!/usr/bin/env sh
set -eu
output=""
while [ $# -gt 0 ]; do
  case "$1" in
    --output|-o) output="${2:-}"; shift 2 ;;
    *) shift ;;
  esac
done
[ -n "$output" ] || exit 2
cp "$ATLAS_TEST_ARCHIVE" "$output"
EOF
chmod +x "$TMP/bin/curl"

PATH="$TMP/bin:$PATH" ATLAS_TEST_ARCHIVE="$ARCHIVE" \
  sh "$ATLAS_ROOT/bootstrap.sh" --target "$TMP/target" --ref refs/tags/v1.0.0 \
  >/tmp/atlas_curl_bootstrap.log 2>&1 \
  || { cat /tmp/atlas_curl_bootstrap.log; echo "FAIL: bootstrap failed" >&2; exit 1; }

if [ -f "$TMP/target/.atlas/manifest.lock.json" ] \
   && [ -f "$TMP/target/.atlas/evals/verify.py" ] \
   && grep -q '"version": "1.0.0-rc.2"' "$TMP/target/.atlas/manifest.lock.json"; then
  echo "PASS: bootstrap installed the pinned base layer"
else
  echo "FAIL: bootstrap output is incomplete or has the wrong version" >&2
  exit 1
fi

echo "test_curl_bootstrap: ALL CHECKS PASSED"
