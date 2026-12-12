# Krux on the Waveshare ESP32-P4-WiFi6-Touch-LCD-3.5.
# The chips on these boards are older than revision 3.
include(boards/mpconfigboard_esp32p4_common.cmake)

list(APPEND SDKCONFIG_DEFAULTS
    boards/sdkconfig.p4_pre_rev3
    ${MICROPY_BOARD_DIR}/sdkconfig.board
)

set(MICROPY_FROZEN_MANIFEST ${MICROPY_BOARD_DIR}/manifest.py)

# Which file under components/krux_board drives this board.
set(KRUX_BOARD WS35)
