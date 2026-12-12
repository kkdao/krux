// Both of these can be set by mpconfigboard.cmake if a BOARD_VARIANT is
// specified.

#ifndef MICROPY_HW_BOARD_NAME
#define MICROPY_HW_BOARD_NAME "Krux P4 Waveshare 3.5"
#endif

#ifndef MICROPY_HW_MCU_NAME
#define MICROPY_HW_MCU_NAME "ESP32-P4"
#endif

// No radio and no network stack on a signer. The sources and the ESP-IDF
// components are left out by KRUX_NO_NETWORK in the build.
#define MICROPY_PY_NETWORK               (0)
#define MICROPY_PY_NETWORK_LAN           (0)
#define MICROPY_PY_ESPNOW                (0)

#define MICROPY_PY_MACHINE_SDCARD           (1)
#define MICROPY_HW_SDMMC_LDO_CHAN_ID        (4)
// This board wires the SD/MMC card to SDMMC slot 0 with a full 4-bit bus.
#define MICROPY_HW_SDMMC_DEFAULT_SLOT       (0)
#define MICROPY_HW_SDMMC_DEFAULT_WIDTH      (4)

#ifndef USB_SERIAL_JTAG_PACKET_SZ_BYTES
#define USB_SERIAL_JTAG_PACKET_SZ_BYTES (64)
#endif

// Enable UART REPL for modules that have an external USB-UART and don't use native USB.
#define MICROPY_HW_ENABLE_UART_REPL     (1)

#define MICROPY_PY_MACHINE_I2S          (1)

// Disable Wi-Fi and Bluetooth by default, these are re-enabled in the WIFI variants
#ifndef MICROPY_PY_NETWORK_WLAN
#define MICROPY_PY_NETWORK_WLAN         (0)
#endif
#ifndef MICROPY_PY_BLUETOOTH
#define MICROPY_PY_BLUETOOTH            (0)
#endif

// hashlib and hmac come from Krux's own C module (cmodules/portable/uhashlib),
// which has SHA-512, RIPEMD-160 and PBKDF2 for embit.
#define MICROPY_PY_HASHLIB              (0)

// The radio chip goes into reset before any Python runs
// (components/krux_board/board_startup.c).
void krux_board_startup(void);
#define MICROPY_BOARD_STARTUP           krux_board_startup

// Krux writes compressed data (kef.py, bbqr.py). The ESP32 port only reads
// it unless this is on.
#define MICROPY_PY_DEFLATE_COMPRESS     (1)
