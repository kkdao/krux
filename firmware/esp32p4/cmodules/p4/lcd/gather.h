// Bits that fly in from all around and become a shape: a wallet's
// fingerprint, or the tick when something was signed.
//
// Like rain.h it knows nothing of LVGL or MicroPython.
#pragma once

#include <stdint.h>

#include "krux_board.h"
#include "krux_shapes.h"

// How far around the shape bits are drawn. All of it is drawn again each
// time, so what else is shown there has to be drawn after it. In layout
// units here, as lcd counts, and in pixels for this file.
#define KRUX_GATHER_AROUND 72
#define KRUX_GATHER_AROUND_PX KRUX_PX(KRUX_GATHER_AROUND)

// The moments it goes through: the shape is complete at WHOLE, then a light
// runs over it once, until END.
#define KRUX_GATHER_WHOLE 390
#define KRUX_GATHER_END 520

// Draws the shape with its top left corner at x, y as it is at one moment.
// The bits are those of `number`, from its first byte on. Colours are plain
// RGB565. Only rows top to bottom are drawn on, both inside.
void krux_gather_draw(uint16_t *pixels, int width, int top, int bottom,
    const krux_shape_t *shape, int x, int y, int moment, const uint8_t *number, int number_size,
    uint16_t bg, uint16_t ink, uint16_t glow);
