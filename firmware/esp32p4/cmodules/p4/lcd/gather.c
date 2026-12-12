// See gather.h. Every picture is worked out from its moment alone: a bit
// starts somewhere around the shape, turns in towards the place it lands
// on, and the shape lights up there as it arrives.
#include "gather.h"

#include <math.h>
#include <stdbool.h>

#define FLIGHT 100  // how long one bit is on its way
#define FRONT 12    // how soft the edge of what is there already is
#define GLOW (KRUX_GATHER_WHOLE - FLIGHT - 255)  // how long it glows
#define SHEEN KRUX_PX(34)  // half the width of the light that runs over it
#define TURN 1.5f   // how far around a bit comes, in radians

// 0 and 1, a row to a byte, the left pixel in the highest bit used
#if KRUX_SCREEN_W >= 720
#define DIGIT_W 8
#define DIGIT_H 13
static const uint8_t digits[2][DIGIT_H] = {
    {0x3c, 0x7e, 0xe7, 0xc3, 0xc3, 0xc3, 0xc3, 0xc3, 0xc3, 0xc3, 0xe7, 0x7e, 0x3c},
    {0x18, 0x38, 0x78, 0x78, 0x18, 0x18, 0x18, 0x18, 0x18, 0x18, 0x18, 0x7e, 0x7e},
};
#elif KRUX_SCREEN_W >= 480
#define DIGIT_W 6
#define DIGIT_H 9
static const uint8_t digits[2][DIGIT_H] = {
    {0x1e, 0x33, 0x33, 0x33, 0x33, 0x33, 0x33, 0x33, 0x1e},
    {0x0c, 0x1c, 0x3c, 0x0c, 0x0c, 0x0c, 0x0c, 0x0c, 0x3f},
};
#else
#define DIGIT_W 4
#define DIGIT_H 6
static const uint8_t digits[2][DIGIT_H] = {
    {0x6, 0x9, 0x9, 0x9, 0x9, 0x6},
    {0x2, 0x6, 0x2, 0x2, 0x2, 0x7},
};
#endif

static uint16_t mix(uint16_t from, uint16_t to, int part) {
    int rest = 255 - part;
    int r = ((from >> 11) & 0x1f) * rest + ((to >> 11) & 0x1f) * part;
    int g = ((from >> 5) & 0x3f) * rest + ((to >> 5) & 0x3f) * part;
    int b = (from & 0x1f) * rest + (to & 0x1f) * part;
    return (uint16_t)(((r + 127) / 255 << 11) | ((g + 127) / 255 << 5) | (b + 127) / 255);
}

static uint32_t scatter(uint32_t v) {
    v ^= v >> 16;
    v *= 0x7feb352d;
    v ^= v >> 15;
    v *= 0x846ca68b;
    return v ^ (v >> 16);
}

void krux_gather_draw(uint16_t *pixels, int width, int top, int bottom,
    const krux_shape_t *shape, int x, int y, int moment, const uint8_t *number, int number_size,
    uint16_t bg, uint16_t ink, uint16_t glow) {
    const int size = shape->size;
    const int x0 = x - KRUX_GATHER_AROUND_PX > 0 ? x - KRUX_GATHER_AROUND_PX : 0;
    const int x1 = x + size + KRUX_GATHER_AROUND_PX < width ? x + size + KRUX_GATHER_AROUND_PX : width;
    const int y0 = y - KRUX_GATHER_AROUND_PX > top ? y - KRUX_GATHER_AROUND_PX : top;
    const int y1 = y + size + KRUX_GATHER_AROUND_PX <= bottom ? y + size + KRUX_GATHER_AROUND_PX : bottom + 1;
    // the light goes from the top left corner to the bottom right one
    const int sheen = (moment - KRUX_GATHER_WHOLE) * (2 * size + 2 * SHEEN)
        / (KRUX_GATHER_END - KRUX_GATHER_WHOLE) - SHEEN;

    for (int py = y0; py < y1; py++) {
        uint16_t *row = &pixels[py * width];
        const int sy = py - y;
        for (int px = x0; px < x1; px++) {
            row[px] = bg;
            const int sx = px - x;
            if (sx < 0 || sx >= size || sy < 0 || sy >= size) {
                continue;
            }
            const int cover = shape->cover[sy * size + sx];
            const int since = moment - FLIGHT - shape->when[sy * size + sx];
            if (cover == 0 || since <= 0) {
                continue;
            }
            uint16_t color = since < GLOW ? mix(glow, ink, since * 255 / GLOW) : ink;
            if (moment > KRUX_GATHER_WHOLE) {
                int off = sx + sy - sheen;
                off = off < 0 ? -off : off;
                if (off < SHEEN) {
                    color = mix(ink, glow, (SHEEN - off) * 255 / SHEEN);
                }
            }
            row[px] = mix(bg, color, since < FRONT ? cover * since / FRONT : cover);
        }
    }

    uint32_t seed = 0;
    for (int i = 0; i < number_size; i++) {
        seed = scatter(seed ^ number[i]);
    }
    const float middle = size / 2.0f;
    for (int i = 0; i < shape->bit_count; i++) {
        const uint16_t *place = shape->bits[i];
        const int flown = moment - place[2];
        if (flown <= 0 || flown >= FLIGHT) {
            continue;
        }
        const uint32_t chance = scatter(seed + i);
        const float part = (float)flown / FLIGHT;
        // slow at first, then drawn in
        const float in = part * part * (1.6f - 0.6f * part);
        const float out = 1.0f - in;
        const float angle = (chance & 0xffff) * (6.2831853f / 65536);
        const float far = middle + KRUX_PX(18) + (chance >> 16) % (KRUX_GATHER_AROUND_PX - KRUX_PX(24));
        const float from_x = far * cosf(angle), from_y = far * sinf(angle);
        const float at_x = from_x * out + (place[0] - middle) * in;
        const float at_y = from_y * out + (place[1] - middle) * in;
        const float turn = TURN * out;
        const float c = cosf(turn), s = sinf(turn);
        const int left = x + (int)(middle + at_x * c - at_y * s) - DIGIT_W / 2;
        const int up = y + (int)(middle + at_x * s + at_y * c) - DIGIT_H / 2;
        // it comes up out of the dark, and is brightest as it lands
        const uint16_t color = part < 0.5f ? mix(bg, ink, (int)(part * 2 * 255))
            : mix(ink, glow, (int)((part - 0.5f) * 2 * 255));
        const int bit = number_size ? number[i / 8 % number_size] >> (7 - i % 8) & 1 : i & 1;
        for (int dy = 0; dy < DIGIT_H; dy++) {
            for (int dx = 0; dx < DIGIT_W; dx++) {
                const int px = left + dx, py = up + dy;
                if (digits[bit][dy] >> (DIGIT_W - 1 - dx) & 1 && px >= x0 && px < x1 && py >= y0
                    && py < y1) {
                    pixels[py * width + px] = color;
                }
            }
        }
    }
}
