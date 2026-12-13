#!/bin/sh
set -eu
cd "$(dirname "$0")"
BASE="$(pwd -P)"
if [ "$(uname -s)" = Darwin ]; then
  DEFAULT_DATA="$HOME/Library/Application Support/Voiceland"
else
  DEFAULT_DATA="${XDG_DATA_HOME:-$HOME/.local/share}/Voiceland"
fi
export VOICELAND_HOME="${VOICELAND_HOME:-$DEFAULT_DATA}"
export UV_PYTHON_INSTALL_DIR="$VOICELAND_HOME/Runtime"
export UV_CACHE_DIR="$VOICELAND_HOME/cache/uv"
export UV_LINK_MODE=copy
export PYTHONNOUSERSITE=1 PYTHONUTF8=1 PYTHONDONTWRITEBYTECODE=1
unset PYTHONHOME PYTHONPATH VIRTUAL_ENV
mkdir -p "$VOICELAND_HOME"
if [ ! -f "$VOICELAND_HOME/ready" ] || [ "${1:-}" = --install ]; then
   echo 'Voiceland | Preparing local runtime / A preparar o ambiente local'
   "$BASE/uv" --no-config python install --no-bin --no-registry 3.12.14
fi
exec "$BASE/uv" --no-config run --offline --no-project --no-python-downloads --managed-python --python 3.12.14 python -u "$BASE/start.py" "$@"
