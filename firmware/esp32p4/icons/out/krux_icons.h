// Made by gen_icons.py. Not edited by hand.
#pragma once
#include <stddef.h>
#include <stdint.h>

// One icon at one size: size by size bytes, each how much of that
// pixel the icon covers.
typedef struct {
    const char *name;
    uint8_t size;
    const uint8_t *coverage;
} krux_icon_t;

extern const krux_icon_t krux_icons[];
extern const size_t krux_icon_count;
