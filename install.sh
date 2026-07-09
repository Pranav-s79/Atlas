#!/usr/bin/env sh
# Atlas installer — copy-only. NO sudo, NO global installs, NO API keys, NO MCP,
# NO dependency installs. It copies auditable, project-local files, backs up any
# file it would overwrite, writes .atlas/manifest.lock.json, and runs the setup
# evals. It hardens common agent failure modes; it is not a sandbox.
#
# Direct use:   ATLAS_SRC=layers/base ATLAS_TARGET=/path/to/repo sh install.sh
# Preferred:    bin/atlas install --recipe base --target /path/to/repo
set -eu

# Locate source layer and target repo.
THIS_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
SRC="${ATLAS_SRC:-$THIS_DIR/layers/base}"
TARGET="${ATLAS_TARGET:-$(pwd)}"
RECIPE="${ATLAS_RECIPE:-base}"

[ -d "$SRC" ] || { echo "install: source layer not found: $SRC" >&2; exit 1; }
[ -d "$TARGET" ] || { echo "install: target dir not found: $TARGET" >&2; exit 1; }

# Find a Python that actually runs. On Windows, `python3` is often a Microsoft
# Store alias stub that errors; we probe each candidate with --version.
find_python() {
  for cand in python3 python py; do
    if command -v "$cand" >/dev/null 2>&1; then
      if "$cand" --version >/dev/null 2>&1; then
        printf '%s\n' "$cand"
        return 0
      fi
    fi
  done
  echo "install: no working Python 3 found (need python3/python on PATH)" >&2
  return 1
}
PY=$(find_python) || exit 1
STAMP=$(date +%Y%m%d-%H%M%S 2>/dev/null || echo backup)
BACKUP_DIR="$TARGET/.atlas/backups/$STAMP"

echo "Atlas install"
echo "  source: $SRC"
echo "  target: $TARGET"
echo "  recipe: $RECIPE"
echo "  policy: copy-only, no sudo, no global installs, no API keys, no MCP"
echo

# Copy every file from SRC into TARGET, backing up existing files first.
# Uses find so it works on POSIX sh without bash-isms. Excludes __pycache__
# (build artifacts, never part of the shipped layer) and any .pyc file.
find "$SRC" -type f -not -path "*/__pycache__/*" -not -name "*.pyc" \
  | while IFS= read -r srcfile; do
  rel=${srcfile#"$SRC"/}
  dest="$TARGET/$rel"
  destdir=$(dirname -- "$dest")
  mkdir -p "$destdir"
  if [ -e "$dest" ]; then
    bdir="$BACKUP_DIR/$(dirname -- "$rel")"
    mkdir -p "$bdir"
    cp -p "$dest" "$bdir/"
    echo "  backup + overwrite: $rel"
  else
    echo "  copy: $rel"
  fi
  cp -p "$srcfile" "$dest"
done

# Make the CLI-invoked scripts executable where the platform honors it.
chmod +x "$TARGET"/.atlas/scripts/*.py 2>/dev/null || true

# Write the lock file recording what was installed.
LOCK="$TARGET/.atlas/manifest.lock.json"
mkdir -p "$TARGET/.atlas"
LAYER_VERSION=$("$PY" - "$SRC/manifest.json" <<'PYEOF'
import json, sys
try:
    with open(sys.argv[1], encoding="utf-8") as f:
        print(json.load(f).get("version", "0.0.0"))
except Exception:
    print("0.0.0")
PYEOF
)
cat > "$LOCK" <<EOF
{
  "atlasLockVersion": "1",
  "recipe": "$RECIPE",
  "layers": [
    { "name": "base", "version": "$LAYER_VERSION" }
  ],
  "installedAt": "$STAMP",
  "policy": {
    "copyOnly": true,
    "symlinks": false,
    "globalInstalls": false,
    "apiKeys": false,
    "mcp": false,
    "dependencyInstalls": false
  },
  "backupDir": ".atlas/backups/$STAMP"
}
EOF
echo
echo "  wrote: .atlas/manifest.lock.json"

echo
echo "Running setup evals (atlas verify)..."
echo
"$PY" "$TARGET/.atlas/evals/verify.py" "$TARGET" || {
  echo
  echo "install: setup evals reported failures (see above)." >&2
  exit 1
}

echo
echo "Atlas base installed. Audit it: docs/atlas/audit.md"
