// The screensaver of the ESP32-P4 boards: characters that rain down the
// screen, with Krux's logo coming up in them now and then.
//
// It knows nothing of LVGL or MicroPython, so the same file runs on a
// computer, where its frames can be looked at.
#pragma once

#include <stdint.h>

// Told of every box a frame changed, both corners inside it. At most one a
// column, well under the 32 LVGL keeps before it sends the whole screen.
typedef void (*krux_rain_changed_t)(int x0, int y0, int x1, int y1);

// Clears the screen to bg and starts the rain. Colours are plain RGB565:
// ink is the theme's own, head is that of the first character of a drop.
void krux_rain_start(uint16_t *pixels, int width, int height, uint16_t bg, uint16_t ink,
    uint16_t head);

// Draws the next frame, of about 50 ms.
void krux_rain_step(krux_rain_changed_t changed);
