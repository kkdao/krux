// See rain.h. The screen is a grid of cells, each with a character and a
// level of light. A drop lights the cell it enters to the full and moves
// on, and every cell dims a little each frame, which makes the tail. Only
// cells whose look changed are drawn again.
#include "rain.h"

#include <stdbool.h>
#include <string.h>

#include "krux_rain.h"

#define CELL KRUX_RAIN_CELL
#define MAX_COLS 24
#define MAX_ROWS 48
#define DROPS 2  // in one column

// The look of a cell: 0 is the background, then the tail, then from INK up
// to HEAD the few shades a drop's first character fades through. A cell of
// the logo goes through the shades from LOGO on as it joins, stays at
// LOGO_WHOLE, and is LOGO_LIT while a drop passes over it.
#define INK 24
#define HEAD 31
#define LOGO 32
#define LOGO_WHOLE (LOGO + 7)
#define LOGO_LIT (LOGO_WHOLE + 1)
#define SHADES (LOGO_LIT + 1)
#define UNDRAWN 0xff

// A level of light is one of the shades above in steps of 1/256.
#define LEVEL(shade) ((shade) * 256)

// In frames, of which there are about 18 a second.
#define FIRST_LOGO 400
#define GATHER 150   // the rain finds the logo's cells
#define HOLD 130     // the logo is whole
#define DISSOLVE 70  // and goes with the rain
#define BETWEEN 900

typedef struct {
    uint16_t level;
    uint16_t fade;  // taken from the level each frame
    uint8_t glyph;
    uint8_t drawn;  // the shade on the screen
    uint8_t joined; // how far it is in the logo, up to all its shades
    bool held;      // in the logo, or on its way out when not
} cell_t;

typedef struct {
    int16_t wait;   // frames until it falls, -1 while it does
    int32_t y;      // in 1/256 of a cell
    uint16_t speed;
    uint16_t top;   // its light, less for one far away
    uint16_t fade;
} drop_t;

// Krux's logo as display.py's SPLASH has it, each bit half a block wide.
// The halves are one cell wide and two high, the shape they have there.
#define LOGO_W 9
#define LOGO_H 11
static const uint16_t logo[LOGO_H] = {
    0x060, 0x060, 0x060, 0x1f8, 0x060, 0x066, 0x06c, 0x078, 0x06c, 0x066, 0x063,
};

static cell_t s_cells[MAX_COLS][MAX_ROWS];
static drop_t s_drops[MAX_COLS][DROPS];
static uint16_t s_shades[SHADES][16];  // a pixel for each shade and coverage
static uint16_t *s_pixels;
static int s_width, s_height, s_cols, s_rows, s_left;
static int s_frame;  // since the rain started or the last logo ended
static int s_logo_at;
static int s_dim;    // how much of 256 the rain around the logo loses

// Throwaway numbers for the picture only. They are not random in any other
// sense, start from a fixed number, and are Krux's entropy nowhere.
static uint32_t s_noise = 0x2545f491;

static uint32_t noise(uint32_t below) {
    s_noise ^= s_noise << 13;
    s_noise ^= s_noise >> 17;
    s_noise ^= s_noise << 5;
    return (s_noise >> 8) % below;
}

static int between(int low, int high) {
    return low + (int)noise((uint32_t)(high - low + 1));
}

// ---- colours ----

static bool neutral(uint16_t c) {
    return c >> 11 == (c & 0x1f) && c >> 11 == ((c >> 6) & 0x1f);
}

// part of 256 of the way from a to b. Green has a bit more than red and
// blue, so between two greys it follows red, or the greys come out tinted.
static uint16_t mix(uint16_t a, uint16_t b, int part) {
    int ar = a >> 11, ag = (a >> 5) & 0x3f, ab = a & 0x1f;
    int br = b >> 11, bg = (b >> 5) & 0x3f, bb = b & 0x1f;
    int r = (ar * (256 - part) + br * part + 128) >> 8;
    int g = (ag * (256 - part) + bg * part + 128) >> 8;
    int bl = (ab * (256 - part) + bb * part + 128) >> 8;
    if (neutral(a) && neutral(b)) {
        g = 2 * r + (r == 31);
    }
    return (uint16_t)((r << 11) | (g << 5) | bl);
}

static int distance(int a, int b) {
    return a > b ? a - b : b - a;
}

static bool alike(uint16_t a, uint16_t b) {
    return distance(a >> 11, b >> 11) + distance((a >> 5) & 0x3f, (b >> 5) & 0x3f) / 2
           + distance(a & 0x1f, b & 0x1f) < 12;
}

static void make_shades(uint16_t bg, uint16_t ink, uint16_t head) {
    // a theme with no colour of its own has the same ink and head, so its
    // tail is paler to let the head stand out
    uint16_t tail = alike(ink, head) ? mix(bg, ink, 150) : mix(bg, ink, 235);
    for (int shade = 0; shade < SHADES; shade++) {
        uint16_t color;
        // the logo's cells are tinted whole, or it would read as loose letters
        uint16_t under = bg;
        if (shade >= LOGO) {
            int part = shade < LOGO_WHOLE ? (shade - LOGO + 1) * 32 : 256;
            color = shade == LOGO_LIT ? head : mix(tail, ink, part);
            under = mix(bg, ink, 70 * part / 256);
        } else if (shade <= INK) {
            // light falls off faster than evenly, or the tail ends abruptly
            int part = shade * 256 / INK;
            color = mix(bg, tail, (part * part / 256 * 2 + part) / 3);
        } else {
            color = mix(tail, head, (shade - INK) * 256 / (HEAD - INK));
        }
        for (int cover = 0; cover < 16; cover++) {
            s_shades[shade][cover] = mix(under, color, cover * 256 / 15);
        }
    }
}

// ---- cells ----

static bool in_logo(int col, int row) {
    int x = col - (s_cols - LOGO_W) / 2;
    int y = row - (s_rows - 2 * LOGO_H) / 2;
    if (x < 0 || x >= LOGO_W || y < 0 || y >= 2 * LOGO_H) {
        return false;
    }
    return (logo[y / 2] >> (LOGO_W - 1 - x)) & 1;
}

static void draw_cell(int col, int row, const cell_t *cell) {
    const uint16_t *shade = s_shades[cell->drawn];
    const uint8_t *cover = krux_rain_glyphs[cell->glyph];
    uint16_t *line = s_pixels + row * CELL * s_width + s_left + col * CELL;
    int high = s_height - row * CELL;  // the last row may be cut
    for (int y = 0; y < CELL && y < high; y++, line += s_width) {
        for (int x = 0; x < CELL; x += 2, cover++) {
            line[x] = shade[*cover >> 4];
            line[x + 1] = shade[*cover & 15];
        }
    }
}

// ---- drops ----

static void new_drop(drop_t *drop, int wait) {
    // near ones are bright and fast, far ones dim and slow
    int near = between(0, 255);
    drop->wait = (int16_t)wait;
    drop->y = 0;
    drop->speed = (uint16_t)(50 + near * 70 / 256 + between(0, 20));
    drop->top = (uint16_t)(near > 90 ? LEVEL(HEAD) + 255 : LEVEL(14) + near * 16);
    // a tail of 9 to 19 cells, however fast it falls
    int cells = between(9, 19);
    drop->fade = (uint16_t)(drop->top * drop->speed / (cells * 256));
}

static void light(int col, int row, const drop_t *drop, bool gathering) {
    cell_t *cell = &s_cells[col][row];
    if (cell->level < drop->top) {
        cell->level = drop->top;
        cell->fade = drop->fade;
    }
    cell->glyph = (uint8_t)noise(KRUX_RAIN_GLYPHS);
    cell->drawn = UNDRAWN;
    if (gathering && in_logo(col, row)) {
        cell->held = true;
    }
}

static void fall(int col, bool gathering) {
    for (int i = 0; i < DROPS; i++) {
        drop_t *drop = &s_drops[col][i];
        if (drop->wait > 0) {
            drop->wait--;
            continue;
        }
        if (drop->wait == 0) {
            drop->wait = -1;
            light(col, 0, drop, gathering);
            continue;
        }
        int was = drop->y >> 8;
        drop->y += drop->speed;
        int now = drop->y >> 8;
        if (now != was && now < s_rows) {
            light(col, now, drop, gathering);
        }
        if (now >= s_rows) {
            new_drop(drop, between(5, 90));
        }
    }
}

// ---- the calls ----

void krux_rain_start(uint16_t *pixels, int width, int height, uint16_t bg, uint16_t ink,
    uint16_t head) {
    s_pixels = pixels;
    s_width = width;
    s_height = height;
    s_cols = width / CELL < MAX_COLS ? width / CELL : MAX_COLS;
    s_rows = (height + CELL - 1) / CELL < MAX_ROWS ? (height + CELL - 1) / CELL : MAX_ROWS;
    s_left = (width - s_cols * CELL) / 2;
    s_frame = 0;
    s_logo_at = FIRST_LOGO;
    s_dim = 0;
    make_shades(bg, ink, head);
    memset(s_cells, 0, sizeof(s_cells));
    for (int i = 0; i < width * height; i++) {
        pixels[i] = bg;
    }
    for (int col = 0; col < s_cols; col++) {
        for (int i = 0; i < DROPS; i++) {
            new_drop(&s_drops[col][i], between(0, 60) + i * between(60, 120));
        }
    }
}

void krux_rain_step(krux_rain_changed_t changed) {
    if (!s_pixels) {
        return;
    }
    int logo_frame = ++s_frame - s_logo_at;
    bool gathering = logo_frame >= 0 && logo_frame < GATHER;
    bool dissolving = logo_frame >= GATHER + HOLD;
    if (logo_frame >= GATHER + HOLD + DISSOLVE) {
        s_frame = 0;
        s_logo_at = BETWEEN;
    }
    if (gathering && s_dim < 120) {
        s_dim += 2;
    } else if (dissolving && s_dim > 0) {
        s_dim -= 2;
    }
    // a few characters change where they are
    for (int i = 0; i < 4; i++) {
        cell_t *cell = &s_cells[noise((uint32_t)s_cols)][noise((uint32_t)s_rows)];
        if (cell->drawn != 0) {
            cell->glyph = (uint8_t)noise(KRUX_RAIN_GLYPHS);
            cell->drawn = UNDRAWN;
        }
    }
    for (int col = 0; col < s_cols; col++) {
        fall(col, gathering);
        int first = -1, last = -1;
        for (int row = 0; row < s_rows; row++) {
            cell_t *cell = &s_cells[col][row];
            cell->level = cell->level > cell->fade ? cell->level - cell->fade : 0;
            // what no drop has found by the end of the gathering comes up
            // by itself, and the logo goes a few cells at a time
            if (gathering && !cell->held && in_logo(col, row)
                && noise((uint32_t)(GATHER - logo_frame)) == 0 && logo_frame > GATHER / 2) {
                cell->held = true;
                cell->glyph = (uint8_t)noise(KRUX_RAIN_GLYPHS);
            }
            int shade = cell->level >> 8;
            if (dissolving && cell->held
                && noise((uint32_t)(GATHER + HOLD + DISSOLVE - logo_frame + 1)) == 0) {
                cell->held = false;
            }
            if (cell->held && cell->joined <= LOGO_WHOLE - LOGO) {
                cell->joined++;
            } else if (!cell->held && cell->joined && --cell->joined == 0) {
                // out of the logo, it fades as the end of a tail does
                cell->level = LEVEL(INK);
                cell->fade = (uint16_t)between(120, 200);
                shade = INK;
            }
            if (cell->joined) {
                shade = shade > INK + 3 ? LOGO_LIT : LOGO + cell->joined - 1;
            } else {
                shade = shade * (256 - s_dim) >> 8;
            }
            if (shade == cell->drawn) {
                continue;
            }
            cell->drawn = (uint8_t)shade;
            draw_cell(col, row, cell);
            first = first < 0 ? row : first;
            last = row;
        }
        if (first >= 0) {
            int bottom = (last + 1) * CELL < s_height ? (last + 1) * CELL : s_height;
            changed(s_left + col * CELL, first * CELL, s_left + (col + 1) * CELL - 1, bottom - 1);
        }
    }
}
