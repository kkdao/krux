// See krux_light.h.
#include <stddef.h>

#include "krux_light.h"

// A change is in the frame being exposed next, and up to two frames from
// before it are still on their way to Python.
#define FRAMES_TO_SHOW 4

// Every n-th pixel each way. About 3000 of a 1288x728 frame.
#define SAMPLE 16

#define HIST 32

static float clampf(float v, float lo, float hi) {
    return v < lo ? lo : v > hi ? hi : v;
}

void krux_light_init(krux_light_t *l, int32_t lines_min, int32_t lines_max,
    const int32_t *gains, int gain_n) {
    l->lines_min = lines_min;
    l->lines_max = lines_max;
    l->gains = gains;
    l->gain_n = gain_n;
    l->lines = lines_max / 2;
    l->gain = 0;
    // between the daylight and the lamp light of Espressif's own tuning file
    // for the OV02C10
    l->red = l->blue = 1.4f;
    krux_light_curve(l, NULL);
    krux_light_level(l, KRUX_LIGHT_DEFAULT);
}

// Splits an amount of light, rows times gain, into the two. A longer
// exposure is less noisy than more gain, so gain is only added at the end.
static void split(krux_light_t *l, float want) {
    int32_t lines = (int32_t)(want / (l->gains[0] / 1000.0f) + 0.5f);
    l->lines = lines < l->lines_min ? l->lines_min :
        lines > l->lines_most ? l->lines_most : lines;
    l->gain = 0;
    while (l->gain + 1 < l->gain_n &&
           l->lines * (l->gains[l->gain + 1] / 1000.0f) <= want) {
        l->gain++;
    }
}

static float amount(const krux_light_t *l) {
    return l->lines * (l->gains[l->gain] / 1000.0f);
}

void krux_light_level(krux_light_t *l, int level) {
    const float target = level / 255.0f, before = l->target;
    l->target = target;
    l->lines_most = level < KRUX_LIGHT_DEFAULT ? l->lines_max / 2 : l->lines_max;
    if (before > 0) {
        split(l, amount(l) * target / before);
    }
    l->wait = FRAMES_TO_SHOW;
}

static float light_of(const uint8_t *curve, float v) {
    if (!curve) {
        return v / 255.0f;
    }
    float x0 = 0, y0 = 0;
    for (int i = 0; i < KRUX_LIGHT_CURVE_POINTS; i++) {
        const float x1 = i == KRUX_LIGHT_CURVE_POINTS - 1 ? 255 : 16 * (i + 1);
        const float y1 = curve[i];
        if (v <= y1) {
            return (x0 + (x1 - x0) * (v - y0) / (y1 - y0)) / 255.0f;
        }
        x0 = x1;
        y0 = y1;
    }
    return 1.0f;
}

void krux_light_curve(krux_light_t *l, const uint8_t *curve) {
    for (int i = 0; i < 32; i++) {
        l->light5[i] = light_of(curve, i * 255.0f / 31);
    }
    for (int i = 0; i < 64; i++) {
        l->light6[i] = light_of(curve, i * 255.0f / 63);
    }
    l->wait = FRAMES_TO_SHOW;
}

bool krux_light_frame(krux_light_t *l, const uint16_t *px, uint32_t w, uint32_t h) {
    if (l->wait > 0) {
        l->wait--;
        return false;
    }
    // The middle three fifths count twice, as that is where the code is.
    float sum = 0, r_sum = 0, g_sum = 0, b_sum = 0;
    uint32_t n = 0, seen = 0, coloured = 0, hist[HIST] = {0};
    for (uint32_t y = SAMPLE / 2; y < h; y += SAMPLE) {
        const bool mid_y = y * 5 > h && y * 5 < h * 4;
        for (uint32_t x = SAMPLE / 2; x < w; x += SAMPLE) {
            const uint16_t p = px[(size_t)y * w + x];
            const float r = l->light5[p >> 11], g = l->light6[(p >> 5) & 0x3f],
                        b = l->light5[p & 0x1f];
            const float light = 0.3f * r + 0.6f * g + 0.1f * b;
            const uint32_t weight = mid_y && x * 5 > w && x * 5 < w * 4 ? 2 : 1;
            sum += weight * light;
            n += weight;
            seen++;
            int bin = (int)(light * HIST);
            hist[bin < HIST ? bin : HIST - 1]++;
            // what is full in one colour says nothing about the others
            if (r < 0.9f && g < 0.9f && b < 0.9f && g > 0.02f) {
                r_sum += r;
                g_sum += g;
                b_sum += b;
                coloured++;
            }
        }
    }
    if (!n) {
        return false;
    }
    const float mean = sum / n;
    // the light that one sample in fifty is brighter than
    int top = HIST - 1;
    for (uint32_t above = hist[top]; above * 50 < seen && top > 0; above += hist[top]) {
        top--;
    }
    float ratio = l->target / (mean > 0.002f ? mean : 0.002f);
    // A bright screen in a dark room must not be burnt out for the sake of
    // the room around it. When the top is full there is no telling by how
    // much, so it goes down in halves.
    const float brightest = (top + 1) / (float)HIST;
    const float room = top == HIST - 1 ? 0.5f : 0.85f / brightest;
    if (room < ratio) {
        ratio = room;
    }
    ratio = clampf(ratio, 0.125f, 8.0f);

    bool changed = false;
    if (ratio < 0.85f || ratio > 1.18f) {
        const int32_t lines = l->lines;
        const int gain = l->gain;
        split(l, amount(l) * ratio);
        changed = lines != l->lines || gain != l->gain;
    }
    // White balance: the colours of a scene are taken to be grey together,
    // within what daylight and lamps need. Half way each time, so it drifts
    // and does not jump.
    if (coloured * 40 > seen && r_sum > 0 && b_sum > 0) {
        const float red = clampf(l->red * g_sum / r_sum, 1.0f, 2.0f);
        const float blue = clampf(l->blue * g_sum / b_sum, 1.0f, 2.0f);
        const float dr = red - l->red, db = blue - l->blue;
        if (dr > 0.12f || dr < -0.12f || db > 0.12f || db < -0.12f) {
            l->red += dr / 2;
            l->blue += db / 2;
            changed = true;
        }
    }
    if (changed) {
        l->wait = FRAMES_TO_SHOW;
    }
    return changed;
}
