// Made by gen_rain.py. Not edited by hand.
#pragma once
#include <stdint.h>

// The side of one character of the rain, in pixels, set by the width of
// the screen so that every screen has about 20 columns.
#ifndef KRUX_RAIN_CELL
#include "krux_board.h"
#if KRUX_SCREEN_W >= 720
#define KRUX_RAIN_CELL 36
#elif KRUX_SCREEN_W >= 480
#define KRUX_RAIN_CELL 24
#else
#define KRUX_RAIN_CELL 16
#endif
#endif

#define KRUX_RAIN_GLYPHS 2

// Two pixels a byte, the left one in the high half.
extern const uint8_t
    krux_rain_glyphs[KRUX_RAIN_GLYPHS][KRUX_RAIN_CELL * KRUX_RAIN_CELL / 2];
