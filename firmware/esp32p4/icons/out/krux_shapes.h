// Made by gen_shapes.py. Not edited by hand.
#pragma once
#include <stdint.h>

// A shape, size by size pixels: how much of each it covers, the
// moment it gets there, and where its bits land, as x, y, moment.
typedef struct {
    const char *name;
    uint16_t size;
    uint16_t bit_count;
    const uint8_t *cover;
    const uint8_t *when;
    const uint16_t (*bits)[3];
} krux_shape_t;

#define KRUX_SHAPE_COUNT 2
extern const krux_shape_t krux_shapes[];
