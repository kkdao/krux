// The fade from one page to the next, and the light under a finger.
//
// Both are LVGL objects above the canvas, so the canvas always holds the
// page as it is and a page never waits for something that moves. The fade
// is a copy of the old page that lies over the new one and turns clear.
// The copy can hold the words of a mnemonic, so it is wiped when the fade
// ends.
#include "motion.h"

#include <string.h>

#include "esp_heap_caps.h"

// A page counts as drawn when nothing was added to it for FADE_QUIET ms,
// and is shown after FADE_LATEST ms in any case.
#define FADE_QUIET 40
#define FADE_LATEST 250
#define FADE_MS 160

// The light stays for LIGHT_HOLD ms, then goes out.
#define LIGHT_OPA 46
#define LIGHT_HOLD 90
#define LIGHT_MS 190

typedef enum { REST, COVERED, FADING } fade_t;

static lv_obj_t *s_canvas;
static const uint16_t *s_pixels;
static size_t s_size;

static lv_obj_t *s_cover;
static lv_image_dsc_t s_picture;
static uint8_t *s_old;
static fade_t s_fade;
static bool s_kept;         // s_old is a copy made by motion_keep()
static bool s_drawn;        // something was drawn on the new page
static uint32_t s_since;    // when this part of the fade began
static uint32_t s_last;     // when the new page was last drawn on

static lv_obj_t *s_light;
static bool s_lit;
static uint32_t s_lit_since;

void motion_init(lv_obj_t *canvas, const uint16_t *pixels, int32_t w, int32_t h) {
    s_canvas = canvas;
    s_pixels = pixels;
    s_size = (size_t)w * h * 2;
    // Without this memory pages change at once, as they do with motion off.
    s_old = heap_caps_aligned_alloc(64, s_size, MALLOC_CAP_SPIRAM);
    if (s_old) {
        memset(s_old, 0, s_size);
        s_picture.header.magic = LV_IMAGE_HEADER_MAGIC;
        s_picture.header.cf = LV_COLOR_FORMAT_RGB565;
        s_picture.header.w = w;
        s_picture.header.h = h;
        s_picture.header.stride = w * 2;
        s_picture.data_size = s_size;
        s_picture.data = s_old;
        s_cover = lv_image_create(lv_obj_get_parent(canvas));
        lv_image_set_src(s_cover, &s_picture);
        lv_obj_set_pos(s_cover, 0, 0);
        lv_obj_add_flag(s_cover, LV_OBJ_FLAG_HIDDEN);
    }
    s_light = lv_obj_create(lv_obj_get_parent(canvas));
    lv_obj_remove_style_all(s_light);
    lv_obj_add_flag(s_light, LV_OBJ_FLAG_HIDDEN);
}

void motion_fade(void) {
    // a page opened while another still fades in joins that fade
    if (!s_old || s_fade != REST) {
        return;
    }
    memcpy(s_old, s_pixels, s_size);
    s_kept = false;
    // The copy shows what is on the glass already, so nothing is sent.
    lv_display_t *disp = lv_obj_get_display(s_canvas);
    lv_display_enable_invalidation(disp, false);
    lv_obj_set_style_image_opa(s_cover, LV_OPA_COVER, 0);
    lv_obj_remove_flag(s_cover, LV_OBJ_FLAG_HIDDEN);
    lv_display_enable_invalidation(disp, true);
    s_fade = COVERED;
    s_drawn = false;
    s_since = lv_tick_get();
}

bool motion_covers(void) {
    if (s_fade != COVERED) {
        return false;
    }
    s_drawn = true;
    s_last = lv_tick_get();
    return true;
}

void motion_cleared(void) {
    s_drawn = false;
}

void motion_ready(void) {
    if (s_fade == COVERED && s_drawn) {
        s_fade = FADING;
        s_since = lv_tick_get();
    }
}

static void fade_end(void) {
    lv_obj_add_flag(s_cover, LV_OBJ_FLAG_HIDDEN);
    memset(s_old, 0, s_size);
    s_fade = REST;
}

bool motion_keep(void) {
    if (!s_old || s_fade != REST) {
        return false;
    }
    memcpy(s_old, s_pixels, s_size);
    s_kept = true;
    return true;
}

const uint16_t *motion_kept(void) {
    return s_kept ? (const uint16_t *)s_old : NULL;
}

void motion_light(int32_t x, int32_t y, int32_t w, int32_t h, int32_t radius, lv_color_t color) {
    lv_obj_set_pos(s_light, x, y);
    lv_obj_set_size(s_light, w, h);
    lv_obj_set_style_radius(s_light, radius, 0);
    lv_obj_set_style_bg_color(s_light, color, 0);
    lv_obj_set_style_bg_opa(s_light, LIGHT_OPA, 0);
    lv_obj_remove_flag(s_light, LV_OBJ_FLAG_HIDDEN);
    s_lit = true;
    s_lit_since = lv_tick_get();
}

// How much is left of something that goes from `full` to nothing in `ms`,
// quick at first and slower towards the end.
static lv_opa_t left_of(uint32_t full, uint32_t passed, uint32_t ms) {
    uint32_t rest = ms - passed;
    return (lv_opa_t)(full * rest / ms * rest / ms);
}

void motion_tick(void) {
    if (s_fade == COVERED) {
        bool quiet = s_drawn && lv_tick_elaps(s_last) >= FADE_QUIET;
        if (quiet || lv_tick_elaps(s_since) >= FADE_LATEST) {
            s_drawn = true;
            motion_ready();
        }
    }
    if (s_fade == FADING) {
        uint32_t passed = lv_tick_elaps(s_since);
        if (passed >= FADE_MS) {
            fade_end();
        } else {
            lv_obj_set_style_image_opa(s_cover, left_of(LV_OPA_COVER, passed, FADE_MS), 0);
        }
    }
    if (s_lit) {
        uint32_t passed = lv_tick_elaps(s_lit_since);
        if (passed >= LIGHT_HOLD + LIGHT_MS) {
            lv_obj_add_flag(s_light, LV_OBJ_FLAG_HIDDEN);
            s_lit = false;
        } else if (passed > LIGHT_HOLD) {
            lv_obj_set_style_bg_opa(s_light, left_of(LIGHT_OPA, passed - LIGHT_HOLD, LIGHT_MS), 0);
        }
    }
}
