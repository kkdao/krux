#!/bin/bash
# For bring up only. Copies Krux's Python, the board description and the
# stand ins for MaixPy's modules onto the board's own storage at /flash, so
# a change to Python can be tried without building an image. A release
# image freezes all of this and loads nothing from storage.
#
# Usage: firmware/esp32p4/tools/push_krux.sh PORT [BOARD]
set -euo pipefail
PORT="$1"
BOARD="${2:-KRUX_P4_WS35}"
HERE="$(cd "$(dirname "$0")/.." && pwd)"
TREE="$(cd "$HERE/../.." && pwd)"
STAGE="$(mktemp -d)"
trap 'rm -rf "$STAGE"' EXIT

cp -R "$TREE/src/krux" "$STAGE/krux"
find "$STAGE" -name '__pycache__' -type d -prune -exec rm -rf {} +
cp "$TREE/src/boot.py" "$STAGE/krux_boot.py"
cp "$HERE/boards/$BOARD/board.py" "$HERE/shims/"*.py "$STAGE/"

cd "$STAGE"
uvx mpremote connect "$PORT" fs cp -r krux krux_boot.py board.py Maix.py fpioa_manager.py :/flash/
