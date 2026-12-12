// Exposure and white balance for a camera sensor that does neither by
// itself, as the OV02C10. Only arithmetic: krux_camera.c measures a frame,
// asks here what to change, and sets it on the sensor.
// firmware/esp32p4/hosttests/test_light.c runs it against a made up camera.
#pragma once

#include <stdbool.h>
#include <stdint.h>

// The image processor's tone curve: what it makes of 16, 32, ... 240, 255.
#define KRUX_LIGHT_CURVE_POINTS 16

typedef struct {
    // what the sensor can do
    int32_t lines_min, lines_max;  // exposure, in rows of the sensor
    const int32_t *gains;          // times 1000, rising
    int gain_n;
    // what it is set to
    int32_t lines;
    int gain;
    float red, blue;               // white balance, against green at 1
    // what the frames should look like
    float target;                  // mean light, 0 to 1
    int32_t lines_most;            // longest exposure wanted now
    int wait;                      // frames until the last change shows
    // light behind a value in a frame, 0 to 1
    float light5[32], light6[64];
} krux_light_t;

void krux_light_init(krux_light_t *l, int32_t lines_min, int32_t lines_max,
    const int32_t *gains, int gain_n);

// level has the meaning it has on the OV5647, 2 to 235: how bright the mean
// should be, out of 255. Below the default of 0x50 the exposure is also kept
// to half a frame, for a camera held in a hand.
#define KRUX_LIGHT_DEFAULT 0x50
void krux_light_level(krux_light_t *l, int level);

// The tone curve the frames come through now, or NULL for none.
void krux_light_curve(krux_light_t *l, const uint8_t *curve);

// Takes a frame in, RGB565. True when lines, gain, red or blue changed and
// have to be set on the sensor.
bool krux_light_frame(krux_light_t *l, const uint16_t *px, uint32_t w, uint32_t h);
