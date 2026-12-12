// The picture object that `sensor.snapshot()` returns and `lcd.display()`
// takes. Its pixels are on Python's heap and belong to that object alone.
#pragma once

#include <stdint.h>
#include "py/obj.h"

typedef struct {
    mp_obj_base_t base;
    uint16_t w, h;
    uint8_t bpp;  // bytes a pixel: 2 is RGB565, 1 is grey
    uint8_t *px;
} krux_image_obj_t;

extern const mp_obj_type_t krux_image_type;

// A picture with its pixels not set. Raises when memory runs out.
krux_image_obj_t *krux_image_new(uint32_t w, uint32_t h, uint32_t bpp);

// The picture behind a Python object. Raises when it is something else.
krux_image_obj_t *krux_image_get(mp_obj_t in);

// Wipes and frees the QR decoder. The next find_qrcodes() makes a new one.
void krux_image_scan_end(void);

// The red, green and blue of an RGB565 pixel as one grey, 0 to 255.
static inline uint8_t krux_grey_of(uint16_t p) {
    uint32_t r = (p >> 11) & 0x1f, g = (p >> 5) & 0x3f, b = p & 0x1f;
    r = (r << 3) | (r >> 2);
    g = (g << 2) | (g >> 4);
    b = (b << 3) | (b >> 2);
    return (uint8_t)((77 * r + 150 * g + 29 * b) >> 8);
}
