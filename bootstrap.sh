#!/usr/bin/env sh
# Atlas remote bootstrap. Downloads an Atlas source archive into a temporary
# directory, then invokes the unchanged copy-only installer from that archive.
# No sudo, global installs, dependencies, API keys, or MCP configuration.
set -eu

REPO="Pranav-s79/Atlas"
REF="${ATLAS_REF:-refs/heads/main}"
TARGET="$(pwd)"

die() { echo "atlas bootstrap: $*" >&2; exit 1; }

while [ $# -gt 0 ]; do
  case "$1" in
    --target) TARGET="${2:-}"; shift 2 ;;
    --ref) REF="${2:-}"; shift 2 ;;
    -h|--help)
      echo "usage: bootstrap.sh [--target DIR] [--ref refs/heads/main|refs/tags/vX.Y.Z|COMMIT]"
      exit 0 ;;
    *) die "unknown argument: $1" ;;
  esac
done

[ -d "$TARGET" ] || die "target directory not found: $TARGET"
case "$REF" in
  ''|*..*|*[!A-Za-z0-9._/-]*) die "unsafe GitHub ref: $REF" ;;
esac
command -v curl >/dev/null 2>&1 || die "curl is required"
command -v tar >/dev/null 2>&1 || die "tar is required"

TMP=$(mktemp -d 2>/dev/null) || die "could not create a temporary directory"
cleanup() { rm -rf "$TMP"; }
trap cleanup EXIT HUP INT TERM

ARCHIVE="$TMP/atlas.tar.gz"
SOURCE="$TMP/source"
URL="https://github.com/$REPO/archive/$REF.tar.gz"

echo "Atlas bootstrap"
echo "  archive: $URL"
echo "  target: $TARGET"
echo "  policy: download source archive, then copy-only install"

curl --fail --location --silent --show-error --proto '=https' --tlsv1.2 \
  "$URL" --output "$ARCHIVE" || die "download failed"
mkdir -p "$SOURCE"
tar -xzf "$ARCHIVE" --strip-components=1 -C "$SOURCE" \
  || die "archive extraction failed"
[ -x "$SOURCE/bin/atlas" ] || [ -f "$SOURCE/bin/atlas" ] \
  || die "archive does not contain the Atlas CLI"

sh "$SOURCE/bin/atlas" install --recipe base --target "$TARGET"
