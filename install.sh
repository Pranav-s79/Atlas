#!/usr/bin/env sh
# Compatibility installer. The native Python installer owns copy semantics.
set -eu

ATLAS_ROOT=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
TARGET=${ATLAS_TARGET:-$(pwd)}
RECIPE=${ATLAS_RECIPE:-base}
[ -z "${ATLAS_SRC:-}" ] || ATLAS_LAYER_ROOT=$ATLAS_SRC
export ATLAS_LAYER_ROOT
for PY in python3 python py; do
  if command -v "$PY" >/dev/null 2>&1 && "$PY" --version >/dev/null 2>&1; then
    PYTHONPATH="$ATLAS_ROOT${PYTHONPATH:+:$PYTHONPATH}" \
      exec "$PY" -m atlas_cli install --recipe "$RECIPE" --target "$TARGET"
  fi
done
echo "install: no working Python 3 found" >&2
exit 1
