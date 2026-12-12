// What moves on the screen of the P4 boards, see motion.c. Every call here
// is made with the lcd module's lock held.
#pragma once

#include <stdbool.h>
#include <stdint.h>
#include "lvgl.h"

// Makes the pieces that move, above the canvas. `pixels` is the canvas's
// own memory, w by h in RGB565.
void motion_init(lv_obj_t *canvas, const uint16_t *pixels, int32_t w, int32_t h);

// The page now on the screen stays there while the next one is drawn, and
// then fades into it.
void motion_fade(void);

// Called for every change to the canvas. True while the old page covers
// it, when there is nothing to send to the panel yet.
bool motion_covers(void);

// The canvas was cleared: an empty page is not shown on its own yet.
void motion_cleared(void);

// The new page is complete, so the fade need not wait for more of it.
void motion_ready(void);

// Keeps a copy of the canvas as it is now, for motion_kept(). False while
// a fade needs that memory, or when there is none.
bool motion_keep(void);

// The copy, or NULL when there is none. The next fade takes its memory.
const uint16_t *motion_kept(void);

// Lights a box up for a moment, for a touch.
void motion_light(int32_t x, int32_t y, int32_t w, int32_t h, int32_t radius, lv_color_t color);

// Moves everything on. Called by the task that runs LVGL, before LVGL.
void motion_tick(void);
