// Made by gen_icons.py. Not edited by hand.
#pragma once
#include <stddef.h>
#include <stdint.h>

// One icon at one size: pixels by pixels bytes, each how much of that
// pixel the icon covers. size is what it is called by, its side on a
// screen 320 wide.
typedef struct {
    const char *name;
    uint8_t size;
    uint8_t pixels;
    const uint8_t *coverage;
} krux_icon_t;

extern const krux_icon_t krux_icons[];
extern const size_t krux_icon_count;
