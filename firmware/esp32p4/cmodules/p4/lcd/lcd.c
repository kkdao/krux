// Krux's `lcd` module on the ESP32-P4 boards.
//
// It answers the calls Krux makes on MaixPy's `lcd` (py_lcd.c there), with
// the same arguments and the same pixels where a page counts on them.
// Every call draws onto one full screen canvas in the large memory. LVGL
// draws the text and the rounded shapes and sends what changed to the
// panel from a task of its own. One mutex is taken by that task and by
// every call here.
//
// What follows MaixPy on purpose:
//  - colours are RGB565 with the two bytes swapped (RED is 0x00F8), which
//    is how Krux's themes hold them
//  - text sits in cells, 12 by 24 units, 24 wide for the glyphs MaixPy
//    calls wide, and draw_string paints the cells' background first
//  - a line stops one pixel short of its end point and fill_rectangle
//    covers exactly w by h pixels
//
// Not here yet: drawing while turned to landscape. Only display() follows
// the rotation, everything else draws upright.
#include <string.h>

#include "py/obj.h"
#include "py/runtime.h"

#include "esp_heap_caps.h"
#include "freertos/FreeRTOS.h"
#include "freertos/semphr.h"
#include "freertos/task.h"
#include "lvgl.h"

#include "krux_board.h"
#include "krux_icons.h"
#include "krux_image.h"
#include "motion.h"
#include "rain.h"
#include "gather.h"

// The handler task's stack. It renders the canvas into the display's
// buffers, never a page.
#define LV_TASK_STACK (16 * 1024)

// The text cell, and the range MaixPy's font code calls wide.
// In layout units, see krux_board.h, and in pixels.
#define CELL_UNITS 12
#define CELL_W KRUX_PX(CELL_UNITS)
#define CELL_H KRUX_PX(24)
#define WIDE_W (2 * CELL_W)
#define WIDE_MIN 0x3000
#define WIDE_MAX 0xFFEF

// MaixPy's colour names, bytes swapped as it has them.
#define C_BLACK 0x0000
#define C_RED 0x00F8
#define C_WHITE 0xFFFF

// The fonts keep the names of their sizes in layout units on every board.
// JetBrains Mono at size 20 advances 12 units a glyph. Its line is 26 units
// high, so a row is drawn a bit up and cut to the cell.
extern const lv_font_t krux_mono20;
// The new look's fonts: Inter in five sizes, and JetBrains Mono for data.
extern const lv_font_t krux_hero26, krux_title16, krux_label14, krux_sub12, krux_small11, krux_data13, krux_big20;
#define FONT_Y_SHIFT ((CELL_H - lv_font_get_line_height(&krux_mono20)) / 2)

#define SCR_W KRUX_SCREEN_W
#define SCR_H KRUX_SCREEN_H

// The same screen in layout units, which is what Python is told and what it
// passes to every call here. The last unit may reach past the last row.
#define UNITS_W 320
#define UNITS_H ((SCR_H * KRUX_SCALE_DEN + KRUX_SCALE_NUM - 1) / KRUX_SCALE_NUM)
// The thickness of a line one unit wide.
#define THIN (KRUX_SCALE_NUM / KRUX_SCALE_DEN)

// The first pixel of a unit, also left of and above the screen. A box from
// x on, w wide, goes from px(x) to px(x + w) - 1, so that two boxes side by
// side touch and never overlap.
static inline mp_int_t px(mp_int_t units) {
    mp_int_t n = units * KRUX_SCALE_NUM;
    return n >= 0 ? n / KRUX_SCALE_DEN : -((-n + KRUX_SCALE_DEN - 1) / KRUX_SCALE_DEN);
}

// How many units so many pixels take up.
static inline mp_int_t units_of(mp_int_t pixels) {
    return (pixels * KRUX_SCALE_DEN + KRUX_SCALE_NUM - 1) / KRUX_SCALE_NUM;
}

static SemaphoreHandle_t s_lock;
static lv_obj_t *s_canvas;
static uint16_t *s_pixels;
static mp_int_t s_rotation = 1;  // 1 and 3 are upright, 0 and 2 on the side
static bool s_mirror;
static bool s_held;  // between hold() and show()
// the rows of the screen that may be drawn on, both inside, see window()
static mp_int_t s_top = 0, s_bottom = SCR_H - 1;

static void lock(void) {
    xSemaphoreTakeRecursive(s_lock, portMAX_DELAY);
}

static void unlock(void) {
    xSemaphoreGiveRecursive(s_lock);
}

static void lv_task(void *arg) {
    (void)arg;
    for (;;) {
        lock();
        motion_tick();
        uint32_t ms = lv_timer_handler();
        unlock();
        if (ms > 30) {
            ms = 30;  // also covers LV_NO_TIMER_READY
        }
        TickType_t ticks = pdMS_TO_TICKS(ms);
        vTaskDelay(ticks ? ticks : 1);
    }
}

static void need_init(void) {
    if (!s_canvas) {
        mp_raise_msg(&mp_type_ValueError, MP_ERROR_TEXT("not init"));
    }
}

// ---- colours ----

// Krux's colour to the canvas's own pixel, and back.
static inline uint16_t pixel_of(mp_int_t c) {
    uint16_t v = (uint16_t)c;
    return (uint16_t)((v << 8) | (v >> 8));
}

static lv_color_t lv_color_of(mp_int_t c) {
    uint16_t p = pixel_of(c);
    uint8_t r = (p >> 11) & 0x1f, g = (p >> 5) & 0x3f, b = p & 0x1f;
    return lv_color_make((r << 3) | (r >> 2), (g << 2) | (g >> 4), (b << 3) | (b >> 2));
}

// ---- pixels, written straight into the canvas ----

// Cuts a box to the part of the screen that may be drawn on. False when
// nothing of it is left.
static bool clip(mp_int_t *x0, mp_int_t *y0, mp_int_t *x1, mp_int_t *y1) {
    if (*x0 < 0) {
        *x0 = 0;
    }
    if (*y0 < s_top) {
        *y0 = s_top;
    }
    if (*x1 > SCR_W - 1) {
        *x1 = SCR_W - 1;
    }
    if (*y1 > s_bottom) {
        *y1 = s_bottom;
    }
    return *x0 <= *x1 && *y0 <= *y1;
}

// Tells LVGL which part of the canvas changed. Both corners are inside.
static void changed(mp_int_t x0, mp_int_t y0, mp_int_t x1, mp_int_t y1) {
    if (motion_covers() || !clip(&x0, &y0, &x1, &y1)) {
        return;
    }
    lv_area_t area = {x0, y0, x1, y1};
    lv_obj_invalidate_area(s_canvas, &area);
}

// Fills the box from x0, y0 to x1, y1, both corners inside it. Does not
// tell LVGL, the caller does that once for all it drew.
static void fill_box(mp_int_t x0, mp_int_t y0, mp_int_t x1, mp_int_t y1, uint16_t pixel) {
    if (!clip(&x0, &y0, &x1, &y1)) {
        return;
    }
    for (mp_int_t y = y0; y <= y1; y++) {
        uint16_t *row = s_pixels + y * SCR_W;
        for (mp_int_t x = x0; x <= x1; x++) {
            row[x] = pixel;
        }
    }
}

// A line as MaixPy draws it: a level or upright one stops one pixel short
// of its end. MaixPy draws no slanted line at all, here it is drawn whole.
// The ends are in pixels.
static void line(mp_int_t x0, mp_int_t y0, mp_int_t x1, mp_int_t y1, uint16_t pixel) {
    if (x0 == x1 && y0 == y1) {
        return;
    }
    if (y0 == y1) {
        if (x1 < x0) {
            mp_int_t t = x0;
            x0 = x1;
            x1 = t;
        }
        fill_box(x0, y0, x1 - 1, y0 + THIN - 1, pixel);
        return;
    }
    if (x0 == x1) {
        if (y1 < y0) {
            mp_int_t t = y0;
            y0 = y1;
            y1 = t;
        }
        fill_box(x0, y0, x0 + THIN - 1, y1 - 1, pixel);
        return;
    }
    mp_int_t dx = x1 > x0 ? x1 - x0 : x0 - x1, sx = x0 < x1 ? 1 : -1;
    mp_int_t dy = y1 > y0 ? y0 - y1 : y1 - y0, sy = y0 < y1 ? 1 : -1;
    mp_int_t err = dx + dy;
    // an end far off the screen must not keep this loop busy
    for (mp_int_t steps = 0; steps < 4 * (SCR_W + SCR_H); steps++) {
        fill_box(x0, y0, x0 + THIN - 1, y0 + THIN - 1, pixel);
        if (x0 == x1 && y0 == y1) {
            break;
        }
        mp_int_t e2 = 2 * err;
        if (e2 >= dy) {
            err += dy;
            x0 += sx;
        }
        if (e2 <= dx) {
            err += dx;
            y0 += sy;
        }
    }
}

// ---- LVGL draws ----

// Starts a draw on the canvas, cut to the box given and to the screen.
// False when the box is off the screen, and then nothing was started.
static bool layer_begin(lv_layer_t *layer, mp_int_t x0, mp_int_t y0, mp_int_t x1, mp_int_t y1) {
    if (!clip(&x0, &y0, &x1, &y1)) {
        return false;
    }
    lv_canvas_init_layer(s_canvas, layer);
    lv_area_t area = {x0, y0, x1, y1};
    layer->_clip_area = area;
    return true;
}

// Carries the draw out, here in the caller's thread. LVGL would mark the
// whole canvas as changed, which on the SPI panel means sending all of it,
// so only the box given is marked.
static void layer_end(lv_layer_t *layer, mp_int_t x0, mp_int_t y0, mp_int_t x1, mp_int_t y1) {
    lv_display_t *disp = lv_obj_get_display(s_canvas);
    lv_display_enable_invalidation(disp, false);
    lv_canvas_finish_layer(s_canvas, layer);
    lv_display_enable_invalidation(disp, true);
    changed(x0, y0, x1, y1);
}

// ---- text ----

// The next code point of a UTF-8 string, 0 at its end. Bytes that are not
// UTF-8 come out as U+FFFD, one a byte.
static uint32_t utf8_next(const uint8_t **s) {
    const uint8_t *p = *s;
    uint32_t c = *p;
    if (c == 0) {
        return 0;
    }
    p++;
    int more = 0;
    if (c >= 0xf0 && c < 0xf8) {
        c &= 0x07;
        more = 3;
    } else if (c >= 0xe0) {
        c = c >= 0xf8 ? 0xfffd : c & 0x0f;
        more = c == 0xfffd ? 0 : 2;
    } else if (c >= 0xc0) {
        c &= 0x1f;
        more = 1;
    } else if (c >= 0x80) {
        c = 0xfffd;
    }
    while (more-- > 0) {
        if ((*p & 0xc0) != 0x80) {
            c = 0xfffd;
            break;
        }
        c = (c << 6) | (*p++ & 0x3f);
    }
    *s = p;
    return c;
}

static inline bool is_wide(uint32_t c) {
    return c >= WIDE_MIN && c <= WIDE_MAX;
}

static mp_int_t text_width(const char *text) {
    const uint8_t *s = (const uint8_t *)text;
    mp_int_t w = 0;
    for (uint32_t c; (c = utf8_next(&s)) != 0;) {
        w += is_wide(c) ? WIDE_W : CELL_W;
    }
    return w;
}

// The glyph drawn for a code point. Spaces of other widths are a space,
// since every cell is the same width, and so is anything LVGL would treat
// as a line end. The few symbols the font has no glyph for get the nearest
// one it has.
static uint32_t glyph_for(uint32_t c) {
    if (c < 0x20 || c == 0x7f || c == 0xa0 || c == 0x2009 || c == 0x202f) {
        return ' ';
    }
    if (c == 0x2011) {
        return '-';
    }
    return c;
}

static size_t utf8_put(char *out, uint32_t c) {
    if (c < 0x80) {
        out[0] = (char)c;
        return 1;
    }
    if (c < 0x800) {
        out[0] = (char)(0xc0 | (c >> 6));
        out[1] = (char)(0x80 | (c & 0x3f));
        return 2;
    }
    if (c < 0x10000) {
        out[0] = (char)(0xe0 | (c >> 12));
        out[1] = (char)(0x80 | ((c >> 6) & 0x3f));
        out[2] = (char)(0x80 | (c & 0x3f));
        return 3;
    }
    out[0] = (char)(0xf0 | (c >> 18));
    out[1] = (char)(0x80 | ((c >> 12) & 0x3f));
    out[2] = (char)(0x80 | ((c >> 6) & 0x3f));
    out[3] = (char)(0x80 | (c & 0x3f));
    return 4;
}

// `size` is in layout units, as Python asks for it.
static const krux_icon_t *find_icon(const char *name, mp_int_t size) {
    for (size_t i = 0; i < krux_icon_count; i++) {
        if (krux_icons[i].size == size && strcmp(krux_icons[i].name, name) == 0) {
            return &krux_icons[i];
        }
    }
    return NULL;
}

// Draws an icon over whatever is there, at a pixel. The lock is held.
static void blend_icon(mp_int_t x, mp_int_t y, const krux_icon_t *icon, uint16_t ink) {
    mp_int_t size = icon->pixels;
    uint32_t ir = (ink >> 11) & 0x1f, ig = (ink >> 5) & 0x3f, ib = ink & 0x1f;
    for (mp_int_t row = 0; row < size; row++) {
        mp_int_t py = y + row;
        if (py < s_top || py > s_bottom) {
            continue;
        }
        for (mp_int_t col = 0; col < size; col++) {
            mp_int_t at = x + col;
            uint32_t a = icon->coverage[row * size + col];
            if (a == 0 || at < 0 || at >= SCR_W) {
                continue;
            }
            uint16_t *p = &s_pixels[py * SCR_W + at];
            uint32_t r = (*p >> 11) & 0x1f, g = (*p >> 5) & 0x3f, b = *p & 0x1f;
            r = (ir * a + r * (255 - a) + 127) / 255;
            g = (ig * a + g * (255 - a) + 127) / 255;
            b = (ib * a + b * (255 - a) + 127) / 255;
            *p = (uint16_t)((r << 11) | (g << 5) | b);
        }
    }
    changed(x, y, x + size - 1, y + size - 1);
}

// The two signs Krux writes before a fingerprint and before a path. The
// fonts have neither, so each is drawn as an icon. Krux always writes a
// space after them, and the icon is wide enough to take some of it.
static const krux_icon_t *mark_icon(uint32_t c) {
    if (c == 0x229a) {
        return find_icon("fingerprint", 20);
    }
    if (c == 0x21b3) {
        return find_icon("path", 17);
    }
    return NULL;
}

// Hands LVGL one run of text whose glyphs are all one cell wide.
static void draw_run(lv_layer_t *layer, mp_int_t x, mp_int_t y, const char *run, mp_int_t cells,
    mp_int_t cell_w, lv_color_t color) {
    lv_draw_label_dsc_t dsc;
    lv_draw_label_dsc_init(&dsc);
    dsc.color = color;
    dsc.font = &krux_mono20;
    dsc.text = run;
    dsc.text_local = 1;  // LVGL keeps a copy, the draw happens later
    dsc.flag = LV_TEXT_FLAG_EXPAND;  // never wrap
    lv_area_t area = {x, y + FONT_Y_SHIFT, x + cells * cell_w - 1,
                      y + FONT_Y_SHIFT + lv_font_get_line_height(&krux_mono20) - 1};
    lv_draw_label(layer, &dsc, &area);
}

// draw_string(x, y, text, color=RED, bg=BLACK)
static mp_obj_t lcd_draw_string(size_t n_args, const mp_obj_t *args) {
    need_init();
    mp_int_t x = px(mp_obj_get_int(args[0])), y = px(mp_obj_get_int(args[1]));
    const char *text = mp_obj_str_get_str(args[2]);
    mp_int_t fg = n_args > 3 ? mp_obj_get_int(args[3]) : C_RED;
    mp_int_t bg = n_args > 4 ? mp_obj_get_int(args[4]) : C_BLACK;
    mp_int_t width = text_width(text);
    if (width == 0) {
        return mp_const_none;
    }
    lv_color_t color = lv_color_of(fg);
    lock();
    fill_box(x, y, x + width - 1, y + CELL_H - 1, pixel_of(bg));
    lv_layer_t layer;
    if (!layer_begin(&layer, x, y, x + width - 1, y + CELL_H - 1)) {
        unlock();
        return mp_const_none;
    }
    // runs of one cell glyphs go to LVGL together, a wide glyph on its own
    char run[96];
    size_t len = 0;
    mp_int_t run_x = x, run_cells = 0, cx = x;
    const uint8_t *s = (const uint8_t *)text;
    for (;;) {
        uint32_t c = utf8_next(&s);
        bool wide = c != 0 && is_wide(c);
        if (run_cells && (c == 0 || wide || len + 5 > sizeof(run))) {
            run[len] = 0;
            draw_run(&layer, run_x, y, run, run_cells, CELL_W, color);
            len = 0;
            run_cells = 0;
        }
        if (c == 0) {
            break;
        }
        if (wide) {
            char one[5];
            one[utf8_put(one, c)] = 0;
            draw_run(&layer, cx, y, one, 1, WIDE_W, color);
            cx += WIDE_W;
            continue;
        }
        if (run_cells == 0) {
            run_x = cx;
        }
        if (c == 0x2588) {
            // The full block is its whole cell and nothing more. The font's
            // own glyph is drawn a pixel past each side so that blocks join,
            // which would mark the cells beside it.
            fill_box(cx, y, cx + CELL_W - 1, y + CELL_H - 1, pixel_of(fg));
            c = ' ';
        }
        if (c == 0xfffd) {
            // what Krux puts where a character has no plain look of its own
            fill_box(cx + 1, y + 3, cx + CELL_W - 2, y + CELL_H - 4, pixel_of(fg));
            fill_box(cx + 2, y + 4, cx + CELL_W - 3, y + CELL_H - 5, pixel_of(bg));
            c = ' ';
        }
        const krux_icon_t *mark = mark_icon(c);
        if (mark != NULL) {
            // in the middle of its cell and the space after it
            blend_icon(cx + (2 * CELL_W - mark->pixels) / 2, y + (CELL_H - mark->pixels) / 2, mark,
                pixel_of(fg));
            c = ' ';
        }
        len += utf8_put(run + len, glyph_for(c));
        run_cells++;
        cx += CELL_W;
    }
    layer_end(&layer, x, y, x + width - 1, y + CELL_H - 1);
    unlock();
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_VAR_BETWEEN(lcd_draw_string_obj, 3, 5, lcd_draw_string);

static mp_obj_t lcd_string_width_px(mp_obj_t text) {
    return mp_obj_new_int(units_of(text_width(mp_obj_str_get_str(text))));
}
static MP_DEFINE_CONST_FUN_OBJ_1(lcd_string_width_px_obj, lcd_string_width_px);

static mp_obj_t lcd_string_has_wide_glyph(mp_obj_t text) {
    const uint8_t *s = (const uint8_t *)mp_obj_str_get_str(text);
    for (uint32_t c; (c = utf8_next(&s)) != 0;) {
        if (is_wide(c)) {
            return MP_OBJ_NEW_SMALL_INT(1);
        }
    }
    return MP_OBJ_NEW_SMALL_INT(0);
}
static MP_DEFINE_CONST_FUN_OBJ_1(lcd_string_has_wide_glyph_obj, lcd_string_has_wide_glyph);

// Where a column or a row of the canvas lies in a picture: between pixel
// `at` and pixel `next`, `part` of 32 of the way.
typedef struct {
    uint16_t at, next;
    uint8_t part;
} place_t;
static place_t *s_places;  // one for each column, then one for each row

// ---- start up and state ----

// init(...). MaixPy's arguments name pins and panel types of K210 boards.
// Here the board file knows its panel, so they are taken and not used.
static mp_obj_t lcd_init(size_t n_args, const mp_obj_t *args, mp_map_t *kw_args) {
    (void)n_args;
    (void)args;
    (void)kw_args;
    s_rotation = 1;
    if (s_canvas) {
        return mp_const_none;
    }
    size_t size = (size_t)SCR_W * SCR_H * 2;
    // the canvas is in the large memory, outside LVGL's own pool
    s_pixels = heap_caps_aligned_alloc(64, size, MALLOC_CAP_SPIRAM);
    s_places = heap_caps_aligned_alloc(64, (SCR_W + SCR_H) * sizeof(place_t), MALLOC_CAP_SPIRAM);
    if (!s_pixels || !s_places) {
        mp_raise_msg(&mp_type_MemoryError, MP_ERROR_TEXT("no memory for the canvas"));
    }
    memset(s_pixels, 0, size);
    s_lock = xSemaphoreCreateRecursiveMutex();
    krux_board_display_start();
    lv_obj_t *canvas = lv_canvas_create(lv_screen_active());
    lv_canvas_set_buffer(canvas, s_pixels, SCR_W, SCR_H, LV_COLOR_FORMAT_RGB565);
    lv_obj_set_pos(canvas, 0, 0);
    s_canvas = canvas;
    motion_init(canvas, s_pixels, SCR_W, SCR_H);
    xTaskCreatePinnedToCore(lv_task, "krux_lv", LV_TASK_STACK, NULL, 2, NULL, 0);
    krux_board_backlight_on();
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_KW(lcd_init_obj, 0, lcd_init);

// rotation([r]). 1 and 3 are upright, 0 and 2 on the side, as Krux uses
// them on every board but the Cube. It changes what width() and height()
// answer.
static mp_obj_t lcd_rotation(size_t n_args, const mp_obj_t *args) {
    if (n_args > 0) {
        mp_int_t r = mp_obj_get_int(args[0]);
        if (r < 0 || r > 3) {
            mp_raise_ValueError(MP_ERROR_TEXT("value:[0,3]"));
        }
        s_rotation = r;
    }
    return MP_OBJ_NEW_SMALL_INT(s_rotation);
}
static MP_DEFINE_CONST_FUN_OBJ_VAR_BETWEEN(lcd_rotation_obj, 0, 1, lcd_rotation);

static bool upright(void) {
    return s_rotation == 1 || s_rotation == 3;
}

static mp_obj_t lcd_width(void) {
    return MP_OBJ_NEW_SMALL_INT(upright() ? UNITS_W : UNITS_H);
}
static MP_DEFINE_CONST_FUN_OBJ_0(lcd_width_obj, lcd_width);

static mp_obj_t lcd_height(void) {
    return MP_OBJ_NEW_SMALL_INT(upright() ? UNITS_H : UNITS_W);
}
static MP_DEFINE_CONST_FUN_OBJ_0(lcd_height_obj, lcd_height);

// mirror([on]). The board file sets the panel's direction, nothing to do.
static mp_obj_t lcd_mirror(size_t n_args, const mp_obj_t *args) {
    if (n_args > 0) {
        s_mirror = mp_obj_is_true(args[0]);
    }
    return MP_OBJ_NEW_SMALL_INT(s_mirror ? 1 : 0);
}
static MP_DEFINE_CONST_FUN_OBJ_VAR_BETWEEN(lcd_mirror_obj, 0, 1, lcd_mirror);

// bgr_to_rgb(on). The board file knows its panel's colour order.
static mp_obj_t lcd_bgr_to_rgb(size_t n_args, const mp_obj_t *args) {
    if (n_args == 0) {
        mp_raise_ValueError(MP_ERROR_TEXT("True or False"));
    }
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_VAR_BETWEEN(lcd_bgr_to_rgb_obj, 0, 1, lcd_bgr_to_rgb);

// register(addr, data). Krux writes panel registers on one K210 board.
// The board file has this panel's own start up table, so nothing is sent.
static mp_obj_t lcd_register(mp_obj_t addr, mp_obj_t data) {
    (void)addr;
    (void)data;
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_2(lcd_register_obj, lcd_register);

// ---- shapes ----

// clear(color=BLACK)
static mp_obj_t lcd_clear(size_t n_args, const mp_obj_t *args) {
    need_init();
    mp_int_t c = n_args > 0 ? mp_obj_get_int(args[0]) : C_BLACK;
    lock();
    fill_box(0, 0, SCR_W - 1, SCR_H - 1, pixel_of(c));
    changed(0, 0, SCR_W - 1, SCR_H - 1);
    motion_cleared();
    unlock();
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_VAR_BETWEEN(lcd_clear_obj, 0, 1, lcd_clear);

// fill_rectangle(x, y, w, h, color, radius=0)
static mp_obj_t lcd_fill_rectangle(size_t n_args, const mp_obj_t *args) {
    need_init();
    mp_int_t x = mp_obj_get_int(args[0]), y = mp_obj_get_int(args[1]);
    mp_int_t w = mp_obj_get_int(args[2]), h = mp_obj_get_int(args[3]);
    mp_int_t c = mp_obj_get_int(args[4]);
    mp_int_t radius = n_args > 5 ? mp_obj_get_int(args[5]) : 0;
    if (w <= 0 || h <= 0) {
        return mp_const_none;
    }
    // MaixPy's own limits on the radius
    if (radius > w / 2 - 1) {
        radius = w / 2 - 1;
    }
    if (radius > h / 2 - 1) {
        radius = h / 2 - 1;
    }
    mp_int_t x0 = px(x), y0 = px(y), x1 = px(x + w) - 1, y1 = px(y + h) - 1;
    lock();
    if (radius <= 0) {
        fill_box(x0, y0, x1, y1, pixel_of(c));
        changed(x0, y0, x1, y1);
    } else {
        lv_layer_t layer;
        (void)layer_begin(&layer, 0, 0, SCR_W - 1, SCR_H - 1);
        lv_draw_rect_dsc_t dsc;
        lv_draw_rect_dsc_init(&dsc);
        dsc.bg_color = lv_color_of(c);
        dsc.bg_opa = LV_OPA_COVER;
        dsc.radius = px(radius);
        lv_area_t area = {x0, y0, x1, y1};
        lv_draw_rect(&layer, &dsc, &area);
        layer_end(&layer, x0, y0, x1, y1);
    }
    unlock();
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_VAR_BETWEEN(lcd_fill_rectangle_obj, 5, 6, lcd_fill_rectangle);

// draw_line(x0, y0, x1, y1, color=BLACK)
static mp_obj_t lcd_draw_line(size_t n_args, const mp_obj_t *args) {
    need_init();
    mp_int_t x0 = px(mp_obj_get_int(args[0])), y0 = px(mp_obj_get_int(args[1]));
    mp_int_t x1 = px(mp_obj_get_int(args[2])), y1 = px(mp_obj_get_int(args[3]));
    mp_int_t c = n_args > 4 ? mp_obj_get_int(args[4]) : C_BLACK;
    lock();
    line(x0, y0, x1, y1, pixel_of(c));
    changed(MIN(x0, x1), MIN(y0, y1), MAX(x0, x1) + THIN - 1, MAX(y0, y1) + THIN - 1);
    unlock();
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_VAR_BETWEEN(lcd_draw_line_obj, 4, 5, lcd_draw_line);

// draw_outline(x, y, w, h, color=BLACK). The box is w + 1 by h + 1 pixels,
// as MaixPy draws it. MaixPy leaves the last corner pixel out, here the
// box is closed.
static mp_obj_t lcd_draw_outline(size_t n_args, const mp_obj_t *args) {
    need_init();
    mp_int_t x0 = mp_obj_get_int(args[0]), y0 = mp_obj_get_int(args[1]);
    mp_int_t x1 = px(x0 + mp_obj_get_int(args[2])), y1 = px(y0 + mp_obj_get_int(args[3]));
    x0 = px(x0);
    y0 = px(y0);
    uint16_t pixel = pixel_of(n_args > 4 ? mp_obj_get_int(args[4]) : C_BLACK);
    lock();
    line(x0, y0, x1, y0, pixel);
    line(x0, y1, x1, y1, pixel);
    line(x0, y0, x0, y1, pixel);
    line(x1, y0, x1, y1, pixel);
    fill_box(x1, y1, x1 + THIN - 1, y1 + THIN - 1, pixel);
    changed(MIN(x0, x1), MIN(y0, y1), MAX(x0, x1) + THIN - 1, MAX(y0, y1) + THIN - 1);
    unlock();
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_VAR_BETWEEN(lcd_draw_outline_obj, 4, 5, lcd_draw_outline);

// draw_circle(x, y, radius, quadrant, color=BLACK). A filled circle around
// x, y. Quadrant 0 is all of it, 1 the top right quarter, 2 top left,
// 3 bottom left, 4 bottom right.
static mp_obj_t lcd_draw_circle(size_t n_args, const mp_obj_t *args) {
    need_init();
    mp_int_t x = mp_obj_get_int(args[0]), y = mp_obj_get_int(args[1]);
    mp_int_t r = mp_obj_get_int(args[2]), quadrant = mp_obj_get_int(args[3]);
    mp_int_t c = n_args > 4 ? mp_obj_get_int(args[4]) : C_BLACK;
    if (r < 0) {
        return mp_const_none;
    }
    lv_area_t area = {px(x - r), px(y - r), px(x + r + 1) - 1, px(y + r + 1) - 1};
    mp_int_t x0 = area.x1, y0 = area.y1, x1 = area.x2, y1 = area.y2;
    if (quadrant == 1 || quadrant == 4) {
        x0 = px(x);
    } else if (quadrant == 2 || quadrant == 3) {
        x1 = px(x + 1) - 1;
    }
    if (quadrant == 1 || quadrant == 2) {
        y1 = px(y + 1) - 1;
    } else if (quadrant == 3 || quadrant == 4) {
        y0 = px(y);
    }
    if (!clip(&x0, &y0, &x1, &y1)) {
        return mp_const_none;
    }
    lock();
    lv_layer_t layer;
    (void)layer_begin(&layer, x0, y0, x1, y1);  // already cut to the screen
    lv_draw_rect_dsc_t dsc;
    lv_draw_rect_dsc_init(&dsc);
    dsc.bg_color = lv_color_of(c);
    dsc.bg_opa = LV_OPA_COVER;
    dsc.radius = LV_RADIUS_CIRCLE;
    lv_draw_rect(&layer, &dsc, &area);
    layer_end(&layer, x0, y0, x1, y1);
    unlock();
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_VAR_BETWEEN(lcd_draw_circle_obj, 4, 5, lcd_draw_circle);

// draw_qr_code_binary(x, y, code, max_width, dark=BLACK, light=WHITE,
// bg=BLACK, on_grid=False). `code` is what qrcode.encode() returns, one bit a module, the
// low bit first. The code is drawn in whole pixels a module, in the middle
// of a max_width square whose rest is painted in the background colour.
// The sums are MaixPy's, in pixels of this screen, so every module is the
// same size and as large as it can be. With on_grid they are done in layout
// units, the way Python does them when it draws a grid over the code.
static mp_obj_t lcd_draw_qr_code_binary(size_t n_args, const mp_obj_t *args) {
    need_init();
    mp_int_t x0 = mp_obj_get_int(args[0]), y0 = mp_obj_get_int(args[1]);
    mp_buffer_info_t code;
    mp_get_buffer_raise(args[2], &code, MP_BUFFER_READ);
    mp_int_t max_width = mp_obj_get_int(args[3]);
    uint16_t dark = pixel_of(n_args > 4 ? mp_obj_get_int(args[4]) : C_BLACK);
    uint16_t light = pixel_of(n_args > 5 ? mp_obj_get_int(args[5]) : C_WHITE);
    uint16_t bg = pixel_of(n_args > 6 ? mp_obj_get_int(args[6]) : C_BLACK);
    if (code.len == 0 || max_width <= 0) {
        return mp_const_none;
    }
    // the largest size whose modules fit in the bits given
    mp_int_t size = 0;
    while ((size_t)(size + 1) * (size + 1) <= code.len * 8) {
        size++;
    }
    const bool on_grid = n_args > 7 && mp_obj_is_true(args[7]);
    const mp_int_t left = px(x0), top = px(y0);
    const mp_int_t right = px(x0 + max_width) - 1, bottom = px(y0 + max_width) - 1;
    const mp_int_t room = on_grid ? max_width : right - left + 1;
    mp_int_t scale = room / (size + 2);  // room for a border one module wide
    mp_int_t border = (room - size * scale) / 2;
    const uint8_t *bits = code.buf;
    lock();
    fill_box(left, top, right, bottom, bg);
    for (mp_int_t my = 0; my < size; my++) {
        for (mp_int_t mx = 0; mx < size; mx++) {
            mp_int_t i = my * size + mx;
            uint16_t pixel = bits[i >> 3] & (1 << (i & 7)) ? dark : light;
            mp_int_t mx0 = border + mx * scale, my0 = border + my * scale;
            if (on_grid) {
                fill_box(px(x0 + mx0), px(y0 + my0), px(x0 + mx0 + scale) - 1,
                    px(y0 + my0 + scale) - 1, pixel);
            } else {
                fill_box(left + mx0, top + my0, left + mx0 + scale - 1, top + my0 + scale - 1,
                    pixel);
            }
        }
    }
    changed(left, top, right, bottom);
    unlock();
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_VAR_BETWEEN(lcd_draw_qr_code_binary_obj, 4, 8, lcd_draw_qr_code_binary);

// Fills in `count` places, over `size` picture pixels from `first` on,
// from the last one back when `back` is set. The middle of a canvas pixel
// is looked up, so a picture shown at its own size comes out untouched.
static void places(place_t *out, mp_int_t count, mp_int_t first, mp_int_t size, bool back) {
    for (mp_int_t i = 0; i < count; i++) {
        mp_int_t at = ((2 * i + 1) * KRUX_SCALE_DEN * 16) / KRUX_SCALE_NUM - 16;
        at = MIN(MAX(at, 0), (size - 1) * 32);
        place_t *p = &out[back ? count - 1 - i : i];
        p->at = first + at / 32;
        p->next = first + MIN(at / 32 + 1, size - 1);
        p->part = at % 32;
    }
}

// A picture's pixel with its green moved up out of the way, so that all
// three colours can be mixed in one go.
#define SPREAD_MASK 0x07e0f81f

static inline uint32_t spread(const krux_image_obj_t *img, mp_int_t x, mp_int_t y) {
    uint32_t v;
    if (img->bpp == 2) {
        v = ((const uint16_t *)img->px)[y * img->w + x];
    } else {
        v = img->px[y * img->w + x];
        v = ((v >> 3) << 11) | ((v >> 2) << 5) | (v >> 3);
    }
    return (v | v << 16) & SPREAD_MASK;
}

static inline uint32_t between(uint32_t a, uint32_t b, uint32_t part) {
    return ((a * (32 - part) + b * part) >> 5) & SPREAD_MASK;
}

static inline uint16_t picture_at(const krux_image_obj_t *img, const place_t *x, const place_t *y) {
    if (KRUX_SCALE_NUM == KRUX_SCALE_DEN && img->bpp == 2) {
        return ((const uint16_t *)img->px)[y->at * img->w + x->at];
    }
    uint32_t v = spread(img, x->at, y->at);
    if (x->part) {
        v = between(v, spread(img, x->next, y->at), x->part);
    }
    if (y->part) {
        uint32_t below = spread(img, x->at, y->next);
        if (x->part) {
            below = between(below, spread(img, x->next, y->next), x->part);
        }
        v = between(v, below, y->part);
    }
    return (uint16_t)(v | v >> 16);
}

// display(img, oft=(x, y), roi=(x, y, w, h)): puts a picture, or the part
// of it roi names, on the screen at oft, cut off at the screen's edges.
// Without oft it goes in the middle. Places are counted in the rotation
// now set, so on the side x runs down the upright screen, and 2 and 0 are
// half a turn apart. A picture pixel is one layout unit, so on a board with
// more pixels the picture is drawn larger, smoothly.
static mp_obj_t lcd_display(size_t n_args, const mp_obj_t *pos_args, mp_map_t *kw_args) {
    enum { ARG_img, ARG_oft, ARG_roi };
    static const mp_arg_t allowed[] = {
        {MP_QSTR_img, MP_ARG_REQUIRED | MP_ARG_OBJ, {.u_obj = MP_OBJ_NULL}},
        {MP_QSTR_oft, MP_ARG_KW_ONLY | MP_ARG_OBJ, {.u_obj = mp_const_none}},
        {MP_QSTR_roi, MP_ARG_KW_ONLY | MP_ARG_OBJ, {.u_obj = mp_const_none}},
    };
    mp_arg_val_t args[MP_ARRAY_SIZE(allowed)];
    mp_arg_parse_all(n_args, pos_args, kw_args, MP_ARRAY_SIZE(allowed), allowed, args);
    need_init();
    const krux_image_obj_t *img = krux_image_get(args[ARG_img].u_obj);
    mp_obj_t *items;

    // the part of the picture, cut to the picture
    mp_int_t rx = 0, ry = 0, rw = img->w, rh = img->h;
    if (args[ARG_roi].u_obj != mp_const_none) {
        mp_obj_get_array_fixed_n(args[ARG_roi].u_obj, 4, &items);
        rx = mp_obj_get_int(items[0]);
        ry = mp_obj_get_int(items[1]);
        rw = mp_obj_get_int(items[2]);
        rh = mp_obj_get_int(items[3]);
        if (rx < 0 || ry < 0 || rx >= img->w || ry >= img->h || rw < 1 || rh < 1) {
            mp_raise_ValueError(MP_ERROR_TEXT("roi is outside the picture"));
        }
        rw = MIN(rw, img->w - rx);
        rh = MIN(rh, img->h - ry);
    }

    // where it goes, cut to the screen
    const mp_int_t sw = upright() ? UNITS_W : UNITS_H, sh = upright() ? UNITS_H : UNITS_W;
    mp_int_t x = (sw - rw) / 2, y = (sh - rh) / 2;
    if (args[ARG_oft].u_obj != mp_const_none) {
        mp_obj_get_array_fixed_n(args[ARG_oft].u_obj, 2, &items);
        x = mp_obj_get_int(items[0]);
        y = mp_obj_get_int(items[1]);
    }
    if (x < 0) {
        rx -= x;
        rw += x;
        x = 0;
    }
    if (y < 0) {
        ry -= y;
        rh += y;
        y = 0;
    }
    if (x >= sw || y >= sh || rw <= 0 || rh <= 0) {
        return mp_const_none;
    }
    rw = MIN(rw, sw - x);
    rh = MIN(rh, sh - y);

    // The box it covers on the upright canvas, in pixels, and for each of
    // its columns and rows the place in the picture. On the side a column
    // of the canvas is a row of the picture.
    const bool side = !upright();
    mp_int_t x0 = side ? (s_rotation == 2 ? UNITS_W - y - rh : y) : x;
    mp_int_t y0 = side ? (s_rotation == 2 ? x : UNITS_H - x - rw) : y;
    mp_int_t x1 = px(x0 + (side ? rh : rw)), y1 = px(y0 + (side ? rw : rh));
    x0 = px(x0);
    y0 = px(y0);
    place_t *across = s_places, *down = s_places + SCR_W;
    x1 = MIN(x1, SCR_W);
    y1 = MIN(y1, SCR_H);
    places(across, x1 - x0, side ? ry : rx, side ? rh : rw, s_rotation == 2);
    places(down, y1 - y0, side ? rx : ry, side ? rw : rh, side && s_rotation == 0);
    lock();
    for (mp_int_t cy = y0; cy < y1; cy++) {
        if (cy < s_top || cy > s_bottom) {
            continue;
        }
        const place_t *v = &down[cy - y0];
        uint16_t *dst = s_pixels + cy * SCR_W + x0;
        for (mp_int_t i = 0; i < x1 - x0; i++) {
            const place_t *u = &across[i];
            *dst++ = side ? picture_at(img, v, u) : picture_at(img, u, v);
        }
    }
    changed(x0, y0, x1 - 1, y1 - 1);
    unlock();
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_KW(lcd_display_obj, 1, lcd_display);

// ---- for board tests ----

// The canvas pixel at x, y, as the colour Krux would pass for it.
static mp_obj_t lcd_get_pixel(mp_obj_t x_in, mp_obj_t y_in) {
    need_init();
    mp_int_t x = mp_obj_get_int(x_in), y = mp_obj_get_int(y_in);
    if (x < 0 || y < 0 || px(x) >= SCR_W || px(y) >= SCR_H) {
        mp_raise_ValueError(MP_ERROR_TEXT("outside the screen"));
    }
    return MP_OBJ_NEW_SMALL_INT(pixel_of(s_pixels[px(y) * SCR_W + px(x)]));
}
static MP_DEFINE_CONST_FUN_OBJ_2(lcd_get_pixel_obj, lcd_get_pixel);

// How many pixels of the box x, y, w, h are not `color`.
static mp_obj_t lcd_count_not(size_t n_args, const mp_obj_t *args) {
    (void)n_args;
    need_init();
    mp_int_t x0 = mp_obj_get_int(args[0]), y0 = mp_obj_get_int(args[1]);
    mp_int_t x1 = px(x0 + mp_obj_get_int(args[2])) - 1, y1 = px(y0 + mp_obj_get_int(args[3])) - 1;
    x0 = px(x0);
    y0 = px(y0);
    uint16_t pixel = pixel_of(mp_obj_get_int(args[4]));
    mp_int_t count = 0;
    if (clip(&x0, &y0, &x1, &y1)) {
        for (mp_int_t y = y0; y <= y1; y++) {
            for (mp_int_t x = x0; x <= x1; x++) {
                count += s_pixels[y * SCR_W + x] != pixel;
            }
        }
    }
    return mp_obj_new_int(count);
}
static MP_DEFINE_CONST_FUN_OBJ_VAR_BETWEEN(lcd_count_not_obj, 5, 5, lcd_count_not);

// How many flushes have reached the panel.
static mp_obj_t lcd_flush_count(void) {
    return mp_obj_new_int_from_uint(krux_board_flush_count());
}
static MP_DEFINE_CONST_FUN_OBJ_0(lcd_flush_count_obj, lcd_flush_count);

// Marks the calling thread's unused stack again and returns how much of it
// is free at this point. stack_free() afterwards tells the least that was
// free at any moment since, so the difference is what the calls in between
// needed. FreeRTOS marks a new stack with 0xa5 and counts what is left of
// the marking, which is what stack_free() reads.
static __attribute__((noinline)) mp_obj_t lcd_stack_mark(void) {
    volatile uint8_t here;
    uint8_t *base = pxTaskGetStackStart(NULL);
    uint8_t *top = (uint8_t *)&here;
    // 512 bytes below this frame are left alone, for memset's own frame and
    // for an interrupt's saved registers
    if (top - base > 1024) {
        memset(base + 64, 0xa5, (size_t)(top - base) - 64 - 512);
    }
    return mp_obj_new_int(top - base);
}
static MP_DEFINE_CONST_FUN_OBJ_0(lcd_stack_mark_obj, lcd_stack_mark);

static mp_obj_t lcd_stack_free(void) {
    return mp_obj_new_int_from_uint(uxTaskGetStackHighWaterMark(NULL));
}
static MP_DEFINE_CONST_FUN_OBJ_0(lcd_stack_free_obj, lcd_stack_free);

// ---- the new look: proportional text, cards and icons ----
//
// These are calls MaixPy does not have. Krux's own pages do not use them,
// only the P4 look does (src/krux/style_p4.py). Colours are Krux's, as in
// every other call here.

typedef struct {
    const lv_font_t *font;
    int8_t cap;  // height of a capital letter in units, which text is centred on
} look_font_t;

static const look_font_t look_fonts[] = {
    {&krux_hero26, 19},
    {&krux_title16, 12},
    {&krux_label14, 10},
    {&krux_sub12, 9},
    {&krux_small11, 8},
    {&krux_data13, 10},
    {&krux_big20, 15},
};

static const look_font_t *look_font(mp_obj_t in) {
    mp_int_t i = mp_obj_get_int(in);
    if (i < 0 || i >= (mp_int_t)MP_ARRAY_SIZE(look_fonts)) {
        mp_raise_ValueError(MP_ERROR_TEXT("no such font"));
    }
    return &look_fonts[i];
}

// A mark in a line of the new look, and where it starts in that line.
typedef struct {
    const krux_icon_t *icon;
    mp_int_t x;
} look_mark_t;

#define LOOK_MARKS 4

// Copies text for one line: what glyph_for() turns into a space becomes
// one, a mark becomes as many spaces as its icon needs, and the copy stops
// where the buffer ends. Returns the width, in pixels.
static mp_int_t look_line(const char *text, const lv_font_t *font, char *out, size_t size,
    look_mark_t *marks, size_t *mark_count) {
    const uint8_t *s = (const uint8_t *)text;
    size_t len = 0;
    mp_int_t w = 0;
    mp_int_t space = lv_font_get_glyph_width(font, ' ', 0);
    for (uint32_t c; (c = utf8_next(&s)) != 0;) {
        c = glyph_for(c);
        mp_int_t times = 1;
        const krux_icon_t *icon = mark_icon(c);
        if (icon != NULL && space > 0) {
            times = (icon->pixels + space - 1) / space;
            c = ' ';
        }
        if (out != NULL) {
            if (len + 5 * times > size) {
                break;
            }
            if (icon != NULL && *mark_count < LOOK_MARKS) {
                marks[*mark_count].icon = icon;
                marks[(*mark_count)++].x = w;
            }
            for (mp_int_t i = 0; i < times; i++) {
                len += utf8_put(out + len, c);
            }
        }
        w += times * lv_font_get_glyph_width(font, c, 0);
    }
    if (out != NULL) {
        out[len] = 0;
    }
    return w;
}

// text_width(text, font)
static mp_obj_t lcd_text_width(mp_obj_t text, mp_obj_t font) {
    return mp_obj_new_int(units_of(
        look_line(mp_obj_str_get_str(text), look_font(font)->font, NULL, 0, NULL, NULL)));
}
static MP_DEFINE_CONST_FUN_OBJ_2(lcd_text_width_obj, lcd_text_width);

// text(x, y, text, color, font): one line starting at x, its capital
// letters centred on y, over whatever is there. Returns its width.
static mp_obj_t lcd_text(size_t n_args, const mp_obj_t *args) {
    need_init();
    mp_int_t x = px(mp_obj_get_int(args[0])), y = px(mp_obj_get_int(args[1]));
    const look_font_t *f = look_font(args[4]);
    char line[192];
    look_mark_t marks[LOOK_MARKS];
    size_t mark_count = 0;
    mp_int_t w = look_line(mp_obj_str_get_str(args[2]), f->font, line, sizeof(line), marks, &mark_count);
    if (w == 0) {
        return mp_obj_new_int(0);
    }
    mp_int_t lh = lv_font_get_line_height(f->font);
    mp_int_t top = y + (px(f->cap) + 1) / 2 - (lh - f->font->base_line);
    lock();
    lv_layer_t layer;
    if (layer_begin(&layer, x, top, x + w + 1, top + lh - 1)) {
        lv_draw_label_dsc_t dsc;
        lv_draw_label_dsc_init(&dsc);
        dsc.color = lv_color_of(mp_obj_get_int(args[3]));
        dsc.font = f->font;
        dsc.text = line;
        dsc.text_local = 1;
        dsc.flag = LV_TEXT_FLAG_EXPAND;
        lv_area_t area = {x, top, x + w + 1, top + lh - 1};
        lv_draw_label(&layer, &dsc, &area);
        layer_end(&layer, x, top, x + w + 1, top + lh - 1);
    }
    for (size_t i = 0; i < mark_count; i++) {
        const krux_icon_t *icon = marks[i].icon;
        blend_icon(x + marks[i].x, y - icon->pixels / 2, icon, pixel_of(mp_obj_get_int(args[3])));
    }
    unlock();
    return mp_obj_new_int(units_of(w));
}
static MP_DEFINE_CONST_FUN_OBJ_VAR_BETWEEN(lcd_text_obj, 5, 5, lcd_text);

// box(x, y, w, h, radius, fill, border=None): a rounded box. fill and
// border are colours, or None for none.
static mp_obj_t lcd_box(size_t n_args, const mp_obj_t *args) {
    need_init();
    mp_int_t x = mp_obj_get_int(args[0]), y = mp_obj_get_int(args[1]);
    mp_int_t w = mp_obj_get_int(args[2]), h = mp_obj_get_int(args[3]);
    mp_int_t radius = mp_obj_get_int(args[4]);
    if (w <= 0 || h <= 0) {
        return mp_const_none;
    }
    mp_int_t x0 = px(x), y0 = px(y), x1 = px(x + w) - 1, y1 = px(y + h) - 1;
    lock();
    lv_layer_t layer;
    if (layer_begin(&layer, x0, y0, x1, y1)) {
        lv_draw_rect_dsc_t dsc;
        lv_draw_rect_dsc_init(&dsc);
        dsc.radius = px(radius);
        dsc.bg_opa = LV_OPA_TRANSP;
        if (args[5] != mp_const_none) {
            dsc.bg_color = lv_color_of(mp_obj_get_int(args[5]));
            dsc.bg_opa = LV_OPA_COVER;
        }
        if (n_args > 6 && args[6] != mp_const_none) {
            dsc.border_color = lv_color_of(mp_obj_get_int(args[6]));
            dsc.border_width = THIN;
            dsc.border_opa = LV_OPA_COVER;
        }
        lv_area_t area = {x0, y0, x1, y1};
        lv_draw_rect(&layer, &dsc, &area);
        layer_end(&layer, x0, y0, x1, y1);
    }
    unlock();
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_VAR_BETWEEN(lcd_box_obj, 6, 7, lcd_box);

// icon(x, y, name, color, size=17): one of the icons, its top left corner
// at x, y, over whatever is there.
static mp_obj_t lcd_icon(size_t n_args, const mp_obj_t *args) {
    need_init();
    mp_int_t x = px(mp_obj_get_int(args[0])), y = px(mp_obj_get_int(args[1]));
    mp_int_t size = n_args > 4 ? mp_obj_get_int(args[4]) : 17;
    const krux_icon_t *icon = find_icon(mp_obj_str_get_str(args[2]), size);
    if (icon == NULL) {
        mp_raise_ValueError(MP_ERROR_TEXT("no such icon"));
    }
    uint16_t ink = pixel_of(mp_obj_get_int(args[3]));
    lock();
    blend_icon(x, y, icon, ink);
    unlock();
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_VAR_BETWEEN(lcd_icon_obj, 4, 5, lcd_icon);

// arc(x, y, radius, width, start, end, color): part of a ring around x,
// y, from start to end degrees, clockwise from the top.
// `radius` is to its outer edge.
static mp_obj_t lcd_arc(size_t n_args, const mp_obj_t *args) {
    (void)n_args;
    need_init();
    mp_int_t x = px(mp_obj_get_int(args[0])), y = px(mp_obj_get_int(args[1]));
    mp_int_t radius = px(mp_obj_get_int(args[2])), width = px(mp_obj_get_int(args[3]));
    mp_int_t start = mp_obj_get_int(args[4]), end = mp_obj_get_int(args[5]);
    if (radius <= 0 || width <= 0 || end <= start) {
        return mp_const_none;
    }
    lock();
    lv_layer_t layer;
    if (layer_begin(&layer, x - radius, y - radius, x + radius, y + radius)) {
        lv_draw_arc_dsc_t dsc;
        lv_draw_arc_dsc_init(&dsc);
        dsc.color = lv_color_of(mp_obj_get_int(args[6]));
        dsc.center.x = x;
        dsc.center.y = y;
        dsc.radius = radius;
        dsc.width = width;
        // LVGL counts from the right
        bool whole = end - start >= 360;
        dsc.start_angle = whole ? 0 : (start + 270) % 360;
        dsc.end_angle = whole ? 360 : (end + 270) % 360;
        lv_draw_arc(&layer, &dsc);
        layer_end(&layer, x - radius, y - radius, x + radius, y + radius);
    }
    unlock();
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_VAR_BETWEEN(lcd_arc_obj, 7, 7, lcd_arc);

// ---- motion, see motion.c ----

// fade(): the page drawn next takes the place of this one with a fade.
static mp_obj_t lcd_fade(void) {
    need_init();
    lock();
    motion_fade();
    unlock();
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_0(lcd_fade_obj, lcd_fade);

static const krux_shape_t *find_shape(mp_obj_t name) {
    const char *wanted = mp_obj_str_get_str(name);
    for (size_t i = 0; i < KRUX_SHAPE_COUNT; i++) {
        if (strcmp(krux_shapes[i].name, wanted) == 0) {
            return &krux_shapes[i];
        }
    }
    mp_raise_ValueError(MP_ERROR_TEXT("no such shape"));
}

// gather(x, y, name, moment, number, bg, ink, glow): the bits of a number,
// given as bytes, become a shape with its top left corner at x, y. moment
// goes from 0 to GATHER_END, and the shape is complete from GATHER_WHOLE
// on. GATHER_AROUND pixels on each side of it are drawn over.
static mp_obj_t lcd_gather(size_t n_args, const mp_obj_t *args) {
    (void)n_args;
    need_init();
    mp_int_t x = px(mp_obj_get_int(args[0])), y = px(mp_obj_get_int(args[1]));
    const krux_shape_t *shape = find_shape(args[2]);
    mp_int_t moment = mp_obj_get_int(args[3]);
    mp_buffer_info_t number;
    mp_get_buffer_raise(args[4], &number, MP_BUFFER_READ);
    uint16_t colors[3];
    for (int i = 0; i < 3; i++) {
        colors[i] = pixel_of(mp_obj_get_int(args[5 + i]));
    }
    mp_int_t end = shape->size + KRUX_GATHER_AROUND_PX - 1;
    lock();
    krux_gather_draw(s_pixels, SCR_W, s_top, s_bottom, shape, x, y, moment, number.buf, number.len,
        colors[0], colors[1], colors[2]);
    changed(x - KRUX_GATHER_AROUND_PX, y - KRUX_GATHER_AROUND_PX, x + end, y + end);
    unlock();
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_VAR_BETWEEN(lcd_gather_obj, 8, 8, lcd_gather);

// gather_size(name): how wide and high one of those shapes is.
static mp_obj_t lcd_gather_size(mp_obj_t name) {
    return MP_OBJ_NEW_SMALL_INT(units_of(find_shape(name)->size));
}
static MP_DEFINE_CONST_FUN_OBJ_1(lcd_gather_size_obj, lcd_gather_size);

// keep(): remembers the screen as it is now, for place(). False when it
// cannot, for instance while a page still fades.
static mp_obj_t lcd_keep(void) {
    need_init();
    lock();
    bool kept = motion_keep();
    unlock();
    return mp_obj_new_bool(kept);
}
static MP_DEFINE_CONST_FUN_OBJ_0(lcd_keep_obj, lcd_keep);

// place(from_x, from_y, from_w, from_h, x, y, w, h): draws a box of the
// screen keep() remembered at another place, as small as w by h. Each pixel
// is the average of all it stands for, so a thing that shrinks stays
// smooth. It is not made for drawing things larger.
static mp_obj_t lcd_place(size_t n_args, const mp_obj_t *args) {
    (void)n_args;
    need_init();
    mp_int_t v[8];
    for (int i = 0; i < 8; i++) {
        v[i] = mp_obj_get_int(args[i]);
    }
    mp_int_t fx = v[0], fy = v[1], fw = v[2], fh = v[3];
    mp_int_t x = v[4], y = v[5], w = v[6], h = v[7];
    if (fx < 0 || fy < 0 || fw <= 0 || fh <= 0 || fw > UNITS_W - fx || fh > UNITS_H - fy
        || w <= 0 || h <= 0 || w > fw || h > fh) {
        mp_raise_ValueError(MP_ERROR_TEXT("bad box"));
    }
    // from here on in pixels
    fw = MIN(px(fx + fw), SCR_W) - px(fx);
    fh = MIN(px(fy + fh), SCR_H) - px(fy);
    w = px(x + w) - px(x);
    h = px(y + h) - px(y);
    fx = px(fx);
    fy = px(fy);
    x = px(x);
    y = px(y);
    mp_int_t x0 = x, y0 = y, x1 = x + w - 1, y1 = y + h - 1;
    lock();
    const uint16_t *kept = motion_kept();
    if (kept && clip(&x0, &y0, &x1, &y1)) {
        // where a pixel's edges fall in the box it comes from, in 1/256
        for (mp_int_t py = y0; py <= y1; py++) {
            uint32_t top = (uint32_t)(py - y) * fh * 256 / h;
            uint32_t bottom = (uint32_t)(py - y + 1) * fh * 256 / h;
            for (mp_int_t at = x0; at <= x1; at++) {
                uint32_t left = (uint32_t)(at - x) * fw * 256 / w;
                uint32_t right = (uint32_t)(at - x + 1) * fw * 256 / w;
                uint64_t r = 0, g = 0, b = 0, all = 0;
                for (uint32_t sy = top / 256; sy * 256 < bottom; sy++) {
                    uint32_t tall = MIN(bottom, (sy + 1) * 256) - MAX(top, sy * 256);
                    const uint16_t *row = &kept[(fy + sy) * SCR_W + fx];
                    for (uint32_t sx = left / 256; sx * 256 < right; sx++) {
                        uint32_t much = tall * (MIN(right, (sx + 1) * 256) - MAX(left, sx * 256));
                        uint16_t p = row[sx];
                        r += (uint64_t)much * (p >> 11);
                        g += (uint64_t)much * ((p >> 5) & 0x3f);
                        b += (uint64_t)much * (p & 0x1f);
                        all += much;
                    }
                }
                s_pixels[py * SCR_W + at] = (uint16_t)(((r + all / 2) / all << 11)
                    | ((g + all / 2) / all << 5) | (b + all / 2) / all);
            }
        }
        changed(x0, y0, x1, y1);
    }
    unlock();
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_VAR_BETWEEN(lcd_place_obj, 8, 8, lcd_place);

// light(x, y, w, h, radius, color): lights a box up for a moment.
static mp_obj_t lcd_light(size_t n_args, const mp_obj_t *args) {
    (void)n_args;
    need_init();
    mp_int_t v[5];
    for (int i = 0; i < 5; i++) {
        v[i] = mp_obj_get_int(args[i]);
    }
    lv_color_t color = lv_color_of(mp_obj_get_int(args[5]));
    lock();
    motion_light(px(v[0]), px(v[1]), px(v[0] + v[2]) - px(v[0]), px(v[1] + v[3]) - px(v[1]), px(v[4]),
        color);
    unlock();
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_VAR_BETWEEN(lcd_light_obj, 6, 6, lcd_light);

// hold(): what is drawn from here on is not shown until show(), so that
// something redrawn many times a second is never seen half done. Every
// hold() needs its show(), also when the drawing between them fails.
static mp_obj_t lcd_hold(void) {
    need_init();
    if (!s_held) {
        lock();
        s_held = true;
    }
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_0(lcd_hold_obj, lcd_hold);

static mp_obj_t lcd_show(void) {
    if (s_held) {
        s_held = false;
        motion_ready();
        unlock();
    }
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_0(lcd_show_obj, lcd_show);

// window(top, bottom): only rows top to bottom - 1 are drawn on, for a list
// that scrolls under what is above and below it. window() is all of them.
static mp_obj_t lcd_window(size_t n_args, const mp_obj_t *args) {
    mp_int_t top = 0, bottom = UNITS_H;
    if (n_args == 2) {
        top = mp_obj_get_int(args[0]);
        bottom = mp_obj_get_int(args[1]);
        if (top < 0 || bottom > UNITS_H || top >= bottom) {
            mp_raise_ValueError(MP_ERROR_TEXT("not on the screen"));
        }
    } else if (n_args == 1) {
        mp_raise_TypeError(MP_ERROR_TEXT("top and bottom, or neither"));
    }
    s_top = px(top);
    s_bottom = MIN(px(bottom), SCR_H) - 1;
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_VAR_BETWEEN(lcd_window_obj, 0, 2, lcd_window);

// ---- the screensaver, in rain.c ----

static void rain_changed(int x0, int y0, int x1, int y1) {
    changed(x0, y0, x1, y1);
}

// rain(bg, ink, head) clears the screen and starts the rain, rain() draws
// its next frame.
static mp_obj_t lcd_rain(size_t n_args, const mp_obj_t *args) {
    need_init();
    if (n_args != 0 && n_args != 3) {
        mp_raise_TypeError(MP_ERROR_TEXT("bg, ink and head, or none"));
    }
    uint16_t colors[3] = {0};
    for (size_t i = 0; i < n_args; i++) {
        colors[i] = pixel_of(mp_obj_get_int(args[i]));
    }
    lock();
    if (n_args == 3) {
        krux_rain_start(s_pixels, SCR_W, SCR_H, colors[0], colors[1], colors[2]);
        changed(0, 0, SCR_W - 1, SCR_H - 1);
    } else {
        krux_rain_step(rain_changed);
    }
    unlock();
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_VAR_BETWEEN(lcd_rain_obj, 0, 3, lcd_rain);

static const mp_rom_map_elem_t lcd_globals_table[] = {
    {MP_ROM_QSTR(MP_QSTR_hold), MP_ROM_PTR(&lcd_hold_obj)},
    {MP_ROM_QSTR(MP_QSTR_show), MP_ROM_PTR(&lcd_show_obj)},
    {MP_ROM_QSTR(MP_QSTR_window), MP_ROM_PTR(&lcd_window_obj)},
    {MP_ROM_QSTR(MP_QSTR___name__), MP_ROM_QSTR(MP_QSTR_lcd)},
    {MP_ROM_QSTR(MP_QSTR_init), MP_ROM_PTR(&lcd_init_obj)},
    {MP_ROM_QSTR(MP_QSTR_width), MP_ROM_PTR(&lcd_width_obj)},
    {MP_ROM_QSTR(MP_QSTR_height), MP_ROM_PTR(&lcd_height_obj)},
    {MP_ROM_QSTR(MP_QSTR_clear), MP_ROM_PTR(&lcd_clear_obj)},
    {MP_ROM_QSTR(MP_QSTR_rotation), MP_ROM_PTR(&lcd_rotation_obj)},
    {MP_ROM_QSTR(MP_QSTR_mirror), MP_ROM_PTR(&lcd_mirror_obj)},
    {MP_ROM_QSTR(MP_QSTR_bgr_to_rgb), MP_ROM_PTR(&lcd_bgr_to_rgb_obj)},
    {MP_ROM_QSTR(MP_QSTR_register), MP_ROM_PTR(&lcd_register_obj)},
    {MP_ROM_QSTR(MP_QSTR_draw_string), MP_ROM_PTR(&lcd_draw_string_obj)},
    {MP_ROM_QSTR(MP_QSTR_string_width_px), MP_ROM_PTR(&lcd_string_width_px_obj)},
    {MP_ROM_QSTR(MP_QSTR_string_has_wide_glyph), MP_ROM_PTR(&lcd_string_has_wide_glyph_obj)},
    {MP_ROM_QSTR(MP_QSTR_fill_rectangle), MP_ROM_PTR(&lcd_fill_rectangle_obj)},
    {MP_ROM_QSTR(MP_QSTR_draw_line), MP_ROM_PTR(&lcd_draw_line_obj)},
    {MP_ROM_QSTR(MP_QSTR_draw_outline), MP_ROM_PTR(&lcd_draw_outline_obj)},
    {MP_ROM_QSTR(MP_QSTR_draw_circle), MP_ROM_PTR(&lcd_draw_circle_obj)},
    {MP_ROM_QSTR(MP_QSTR_draw_qr_code_binary), MP_ROM_PTR(&lcd_draw_qr_code_binary_obj)},
    {MP_ROM_QSTR(MP_QSTR_display), MP_ROM_PTR(&lcd_display_obj)},
    {MP_ROM_QSTR(MP_QSTR_get_pixel), MP_ROM_PTR(&lcd_get_pixel_obj)},
    {MP_ROM_QSTR(MP_QSTR_count_not), MP_ROM_PTR(&lcd_count_not_obj)},
    {MP_ROM_QSTR(MP_QSTR_flush_count), MP_ROM_PTR(&lcd_flush_count_obj)},
    {MP_ROM_QSTR(MP_QSTR_stack_mark), MP_ROM_PTR(&lcd_stack_mark_obj)},
    {MP_ROM_QSTR(MP_QSTR_stack_free), MP_ROM_PTR(&lcd_stack_free_obj)},
    // the new look
    {MP_ROM_QSTR(MP_QSTR_text), MP_ROM_PTR(&lcd_text_obj)},
    {MP_ROM_QSTR(MP_QSTR_text_width), MP_ROM_PTR(&lcd_text_width_obj)},
    {MP_ROM_QSTR(MP_QSTR_box), MP_ROM_PTR(&lcd_box_obj)},
    {MP_ROM_QSTR(MP_QSTR_icon), MP_ROM_PTR(&lcd_icon_obj)},
    {MP_ROM_QSTR(MP_QSTR_arc), MP_ROM_PTR(&lcd_arc_obj)},
    {MP_ROM_QSTR(MP_QSTR_gather), MP_ROM_PTR(&lcd_gather_obj)},
    {MP_ROM_QSTR(MP_QSTR_gather_size), MP_ROM_PTR(&lcd_gather_size_obj)},
    {MP_ROM_QSTR(MP_QSTR_GATHER_AROUND), MP_ROM_INT(KRUX_GATHER_AROUND)},
    {MP_ROM_QSTR(MP_QSTR_GATHER_WHOLE), MP_ROM_INT(KRUX_GATHER_WHOLE)},
    {MP_ROM_QSTR(MP_QSTR_GATHER_END), MP_ROM_INT(KRUX_GATHER_END)},
    {MP_ROM_QSTR(MP_QSTR_keep), MP_ROM_PTR(&lcd_keep_obj)},
    {MP_ROM_QSTR(MP_QSTR_place), MP_ROM_PTR(&lcd_place_obj)},
    {MP_ROM_QSTR(MP_QSTR_fade), MP_ROM_PTR(&lcd_fade_obj)},
    {MP_ROM_QSTR(MP_QSTR_light), MP_ROM_PTR(&lcd_light_obj)},
    {MP_ROM_QSTR(MP_QSTR_rain), MP_ROM_PTR(&lcd_rain_obj)},
    {MP_ROM_QSTR(MP_QSTR_FONT_HERO), MP_ROM_INT(0)},
    {MP_ROM_QSTR(MP_QSTR_FONT_TITLE), MP_ROM_INT(1)},
    {MP_ROM_QSTR(MP_QSTR_FONT_LABEL), MP_ROM_INT(2)},
    {MP_ROM_QSTR(MP_QSTR_FONT_SUB), MP_ROM_INT(3)},
    {MP_ROM_QSTR(MP_QSTR_FONT_SMALL), MP_ROM_INT(4)},
    {MP_ROM_QSTR(MP_QSTR_FONT_DATA), MP_ROM_INT(5)},
    {MP_ROM_QSTR(MP_QSTR_FONT_BIG), MP_ROM_INT(6)},
    // MaixPy's colour names, in its byte order
    {MP_ROM_QSTR(MP_QSTR_BLACK), MP_ROM_INT(0x0000)},
    {MP_ROM_QSTR(MP_QSTR_NAVY), MP_ROM_INT(0x0F00)},
    {MP_ROM_QSTR(MP_QSTR_DARKGREEN), MP_ROM_INT(0xE003)},
    {MP_ROM_QSTR(MP_QSTR_DARKCYAN), MP_ROM_INT(0xEF03)},
    {MP_ROM_QSTR(MP_QSTR_MAROON), MP_ROM_INT(0x0078)},
    {MP_ROM_QSTR(MP_QSTR_PURPLE), MP_ROM_INT(0x0F78)},
    {MP_ROM_QSTR(MP_QSTR_OLIVE), MP_ROM_INT(0xE07B)},
    {MP_ROM_QSTR(MP_QSTR_LIGHTGREY), MP_ROM_INT(0x18C6)},
    {MP_ROM_QSTR(MP_QSTR_DARKGREY), MP_ROM_INT(0xEF7B)},
    {MP_ROM_QSTR(MP_QSTR_BLUE), MP_ROM_INT(0x1F00)},
    {MP_ROM_QSTR(MP_QSTR_GREEN), MP_ROM_INT(0xE007)},
    {MP_ROM_QSTR(MP_QSTR_CYAN), MP_ROM_INT(0xFF07)},
    {MP_ROM_QSTR(MP_QSTR_RED), MP_ROM_INT(0x00F8)},
    {MP_ROM_QSTR(MP_QSTR_MAGENTA), MP_ROM_INT(0x1FF8)},
    {MP_ROM_QSTR(MP_QSTR_YELLOW), MP_ROM_INT(0xE0FF)},
    {MP_ROM_QSTR(MP_QSTR_WHITE), MP_ROM_INT(0xFFFF)},
    {MP_ROM_QSTR(MP_QSTR_ORANGE), MP_ROM_INT(0x20FD)},
    {MP_ROM_QSTR(MP_QSTR_GREENYELLOW), MP_ROM_INT(0xE5AF)},
    {MP_ROM_QSTR(MP_QSTR_PINK), MP_ROM_INT(0x1FF8)},
};
static MP_DEFINE_CONST_DICT(lcd_globals, lcd_globals_table);

const mp_obj_module_t mp_module_lcd = {
    .base = {&mp_type_module},
    .globals = (mp_obj_dict_t *)&lcd_globals,
};
MP_REGISTER_MODULE(MP_QSTR_lcd, mp_module_lcd);
