// What Krux's C modules ask of a board: its screen, its backlight and the
// radio chip's reset line. One file per board answers these.
//
// The board files started as kiss-signer's (MIT), main/board_*.c at
// f7d7cef1, with its own app's camera, scan and flip code taken out and the
// screen left in the glass's own direction, portrait, which is how Krux
// draws.
#pragma once

#include <stdbool.h>
#include <stdint.h>
#include "driver/i2c_master.h"
#include "lvgl.h"

// The canvas, in pixels. Set by the board file's header section below.
#if defined(KRUX_BOARD_WS35)
#define KRUX_BOARD_NAME "Waveshare ESP32-P4-WIFI6-Touch-LCD-3.5"
#define KRUX_SCREEN_W 320
#define KRUX_SCREEN_H 480
// The camera sensor, an OV5647, by the number in its own ID registers.
#define KRUX_CAMERA_ID 0x5647
#else
#error "no KRUX_BOARD_* chosen"
#endif

// Holds the Wi-Fi and Bluetooth chip in reset. Called before any Python
// runs, and latched so it survives a soft reset.
void krux_board_radio_hold(void);
bool krux_board_radio_is_held(void);

// MicroPython's start up hook for these boards (MICROPY_BOARD_STARTUP).
void krux_board_startup(void);

void krux_board_backlight_on(void);
// 0 to 100.
void krux_board_backlight_level(int pct);

// Starts the panel and LVGL, and returns LVGL's display for it.
lv_display_t *krux_board_display_start(void);

// The one door to an SPI panel. x2 and y2 are exclusive. `px` is RGB565 in
// the panel's byte order. With `cam` set the call returns when the pixels
// are on the glass.
bool krux_board_blit(int x1, int y1, int x2, int y2, const void *px, bool cam);
void krux_board_panel_black(void);

// The I2C bus the touch controller and the camera share, made on first use.
// NULL if it cannot be made.
i2c_master_bus_handle_t krux_board_i2c_bus(void);

// How many of LVGL's flushes have reached the panel, for board tests.
uint32_t krux_board_flush_count(void);
