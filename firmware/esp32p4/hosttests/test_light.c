// Runs krux_light.c on a computer, against a camera that shows a change
// three frames late, with noise and with colours that fill up.
//
//   cc -Wall -Wextra -I components/krux_camera hosttests/test_light.c \
//      components/krux_camera/krux_light.c -lm -o /tmp/test_light && /tmp/test_light
#include <math.h>
#include <stdio.h>
#include <stdlib.h>

#include "krux_light.h"

#define W 1288
#define H 728
#define LATE 3

static const uint8_t curve[16] = {72, 99, 119, 136, 151, 164, 175, 186,
                                  197, 206, 215, 224, 232, 240, 248, 255};
static uint16_t frame[W * H];
static int failed;

typedef struct { const char *name; float room, code, share, red, blue; } scene_t;

static int tone(float v, int top) {
    v = v < 0 ? 0 : v > 1 ? 1 : v;
    float x = v * 255, x0 = 0, y0 = 0, y = 255;
    for (int i = 0; i < 16; i++) {
        float x1 = i == 15 ? 255 : 16 * (i + 1), y1 = curve[i];
        if (x <= x1) { y = y0 + (y1 - y0) * (x - x0) / (x1 - x0); break; }
        x0 = x1; y0 = y1;
    }
    return (int)(y / 255 * top + 0.5f);
}

// a room, and a QR code on a screen in the middle of it, half of it white
static void expose(const scene_t *s, float amount, float red, float blue) {
    const float side = sqrtf(s->share);
    for (int y = 8; y < H; y += 16) {
        for (int x = 8; x < W; x += 16) {
            const int in = fabsf(x / (float)W - .5f) < side / 2 && fabsf(y / (float)H - .5f) < side / 2;
            float v = in ? ((x / 16 + y / 16) % 2 ? s->code : 0.02f * s->code)
                         : s->room * (0.4f + 1.2f * ((x * 7 + y * 13) % 97) / 97);
            v = v * amount + 0.01f * (rand() / (float)RAND_MAX - .5f);
            frame[y * W + x] = (uint16_t)(tone(v / s->red * red, 31) << 11 | tone(v, 63) << 5 |
                                          tone(v / s->blue * blue, 31));
        }
    }
}

static void run(krux_light_t *l, const scene_t *s, int level, int32_t most) {
    krux_light_level(l, level);
    float late[LATE][3];
    for (int i = 0; i < LATE; i++) {
        late[i][0] = l->lines * l->gains[l->gain] / 1000.f; late[i][1] = l->red; late[i][2] = l->blue;
    }
    int last = 0, changes = 0;
    for (int f = 1; f <= 200; f++) {
        expose(s, late[0][0], late[0][1], late[0][2]);
        if (krux_light_frame(l, frame, W, H)) { last = f; changes++; }
        for (int i = 0; i + 1 < LATE; i++) for (int k = 0; k < 3; k++) late[i][k] = late[i + 1][k];
        late[LATE - 1][0] = l->lines * l->gains[l->gain] / 1000.f;
        late[LATE - 1][1] = l->red; late[LATE - 1][2] = l->blue;
    }
    const float amount = l->lines * l->gains[l->gain] / 1000.f, white = s->code * amount;
    const int ok = last <= 60 && l->lines <= most && l->lines >= l->lines_min &&
        fabsf(l->red - s->red) < .25f && fabsf(l->blue - s->blue) < .25f && white < 1.3f &&
        (white > 0.1f || (l->lines == most && l->gain == l->gain_n - 1));
    printf("%s %-28s level %02x: %4d rows, gain %5.2f, red %.2f blue %.2f, white at %.2f, "
           "settled after frame %d, %d changes\n", ok ? "ok  " : "FAIL", s->name, level, (int)l->lines,
        l->gains[l->gain] / 1000.f, l->red, l->blue, white, last, changes);
    failed |= !ok;
}

int main(void) {
    int32_t gains[198];
    for (int i = 0; i < 198; i++) gains[i] = (int32_t)(1000 * powf(66.f, i / 197.f));
    const scene_t scenes[] = {
        {"daylight", 2e-2f, 3e-2f, .25f, 1.6f, 1.2f},
        {"lamp, paper", 5e-4f, 8e-4f, .25f, 1.15f, 1.8f},
        {"screen in a dark room", 2e-6f, 1e-3f, .1f, 1.4f, 1.4f},
        {"screen fills the picture", 1e-4f, 1e-3f, .8f, 1.5f, 1.5f},
        {"night", 4e-6f, 8e-6f, .25f, 1.4f, 1.4f}};
    for (int level = 0x28; level <= 0x50; level += 0x28) {
        krux_light_t l = {0};
        krux_light_init(&l, 8, 1149, gains, 198);
        krux_light_curve(&l, curve);
        // one after the other, so each starts from the wrong light
        for (unsigned i = 0; i < sizeof scenes / sizeof scenes[0]; i++)
            run(&l, &scenes[i], level, level < 0x50 ? 574 : 1149);
        run(&l, &scenes[0], level, level < 0x50 ? 574 : 1149);
    }
    puts(failed ? "FAILED" : "all ok");
    return failed;
}
