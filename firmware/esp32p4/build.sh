#!/bin/bash
# Builds the Krux image for one ESP32-P4 board inside the pinned ESP-IDF
# image.
# Usage: firmware/esp32p4/build.sh [BOARD]
# BOARD is a folder under firmware/esp32p4/boards.
set -euo pipefail
BOARD="${1:-KRUX_P4_WS35}"
# ESP-IDF v6.1, pinned by digest.
IMAGE="espressif/idf@sha256:81893c71bb5e570088901f21def8684c25cd2a9020281bd01b843a7655edb18c"
HERE="$(cd "$(dirname "$0")" && pwd)"
TREE="$(cd "$HERE/../.." && pwd)"
# The worktree's git data lives in the main checkout, so both are mounted
# at the paths they have on the Mac and git works inside the container.
COMMON="$(cd "$TREE" && cd "$(git rev-parse --git-common-dir)" && pwd)"
MP="$HERE/micropython"
BUILD="$MP/ports/esp32/build-$BOARD"

# Patches over the pinned MicroPython checkout. One that is already
# applied is left as it is.
for patch in "$HERE"/patches/*.patch; do
    if git -C "$MP" apply --reverse --check "$patch" 2>/dev/null; then
        continue
    fi
    git -C "$MP" apply "$patch"
    echo "applied $(basename "$patch")"
done

# The frozen Python carries its own list of names, made once and not made
# again when a C module adds a name of its own. An old one then fails to
# compile with "redeclaration of enumerator", so it is made fresh each time.
rm -f "$BUILD/frozen_content.c"

# ESP-IDF keeps the settings of the last build and prefers them over the
# board's settings files, so a change to those files would never arrive.
# The kept settings are dropped when a settings file is newer.
if [ -f "$BUILD/sdkconfig" ]; then
    for f in "$HERE/boards/$BOARD"/sdkconfig* "$HERE/boards/$BOARD"/*.csv \
        "$HERE/boards/$BOARD/mpconfigboard.cmake"; do
        if [ -e "$f" ] && [ "$f" -nt "$BUILD/sdkconfig" ]; then
            echo "settings changed ($(basename "$f")), dropping the kept ones"
            rm -f "$BUILD/sdkconfig"
            break
        fi
    done
fi

# MicroPython's own submodules are fetched once for a MicroPython commit.
# The step that does it sets the whole project up first, which takes
# minutes, so it is skipped once it has been done.
STAMP="$BUILD/.krux-submodules"
MPREV="$(git -C "$MP" rev-parse HEAD)"
SUBMODULES="make -C ports/esp32 BOARD_DIR=$HERE/boards/$BOARD submodules"
if [ -f "$STAMP" ] && [ "$(cat "$STAMP")" = "$MPREV" ]; then
    SUBMODULES="true"
fi

# KRUX_NO_NETWORK is read by the patched esp32_common.cmake.
docker run --rm -e KRUX_NO_NETWORK=1 \
    -v "$TREE:$TREE" -v "$COMMON:$COMMON" -w "$MP" "$IMAGE" bash -lc "
  set -e
  git config --global --add safe.directory '*'
  make -C mpy-cross -j8
  $SUBMODULES
  make -C ports/esp32 BOARD_DIR=$HERE/boards/$BOARD USER_C_MODULES=$HERE/cmodules/micropython.cmake -j8
"
echo "$MPREV" > "$STAMP"

# A signer has no radio. The build fails if any network code was linked.
NET='lib(lwip|esp_wifi|esp_netif|esp_eth|bt|wpa_supplicant|esp_hosted|esp_wifi_remote|mdns|esp_coex|esp_phy|net80211|pp|espnow|esp-tls|esp_http_client|esp_http_server|tcp_transport)\.a\('
if ! grep -q 'libmain' "$BUILD/micropython.map"; then
    echo "FAIL: no map of the image to look for network code in" >&2
    exit 1
fi
if grep -E -q "$NET" "$BUILD/micropython.map"; then
    echo "FAIL: network code is linked into the image:" >&2
    grep -E -o "$NET[^)]*\)" "$BUILD/micropython.map" | sort | uniq -c | sort -rn | head -40 >&2
    exit 1
fi
echo "no network code linked"
ls -la "$BUILD/micropython.bin" "$BUILD/bootloader/bootloader.bin" "$BUILD/partition_table/partition-table.bin"
