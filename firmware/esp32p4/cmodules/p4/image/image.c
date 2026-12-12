// Krux's `image` module on the ESP32-P4 boards: the picture object, with
// the calls Krux makes on MaixPy's. What each call answers follows
// MaixPy's omv code (py_image.c, stats.c, qrcode.c).
//
// Not here yet: what the pages that scan metal plates and save pictures
// use (find_rects, binary, set_pixel, save and the like).
#include <math.h>
#include <string.h>

#include "py/runtime.h"
#include "py/objstr.h"

#include "esp_heap_caps.h"

#include "k_quirc.h"
#include "krux_image.h"

// ---- the decoder ----

// Kept between frames, as k_quirc asks: what it learns about the light in
// one frame helps the next. Freed when the camera stops.
static k_quirc_t *s_decoder;
static k_quirc_result_t *s_result;  // too large for the main thread's stack

static void wipe(void *p, size_t len) {
    volatile uint8_t *b = p;
    while (len--) {
        *b++ = 0;
    }
}

void krux_image_scan_end(void) {
    k_quirc_destroy(s_decoder);  // wipes the frame and what was read
    s_decoder = NULL;
    if (s_result) {
        wipe(s_result, sizeof(*s_result));
        heap_caps_free(s_result);
        s_result = NULL;
    }
}

static uint8_t *scan_begin(uint32_t w, uint32_t h) {
    if (!s_result) {
        s_result = heap_caps_calloc(1, sizeof(*s_result), MALLOC_CAP_SPIRAM);
    }
    if (!s_decoder) {
        s_decoder = k_quirc_new();
    }
    if (!s_result || !s_decoder || k_quirc_resize(s_decoder, w, h) != 0) {
        return NULL;
    }
    return k_quirc_begin(s_decoder, NULL, NULL);
}

// ---- a QR code that was read ----

typedef struct {
    mp_obj_base_t base;
    mp_obj_t payload;
    mp_obj_t version;
} qrcode_obj_t;

static mp_obj_t qrcode_payload(mp_obj_t self) {
    return ((qrcode_obj_t *)MP_OBJ_TO_PTR(self))->payload;
}
static MP_DEFINE_CONST_FUN_OBJ_1(qrcode_payload_obj, qrcode_payload);

static mp_obj_t qrcode_version(mp_obj_t self) {
    return ((qrcode_obj_t *)MP_OBJ_TO_PTR(self))->version;
}
static MP_DEFINE_CONST_FUN_OBJ_1(qrcode_version_obj, qrcode_version);

static const mp_rom_map_elem_t qrcode_locals_table[] = {
    {MP_ROM_QSTR(MP_QSTR_payload), MP_ROM_PTR(&qrcode_payload_obj)},
    {MP_ROM_QSTR(MP_QSTR_version), MP_ROM_PTR(&qrcode_version_obj)},
};
static MP_DEFINE_CONST_DICT(qrcode_locals, qrcode_locals_table);

static MP_DEFINE_CONST_OBJ_TYPE(
    krux_qrcode_type, MP_QSTR_qrcode, MP_TYPE_FLAG_NONE,
    locals_dict, &qrcode_locals);

// ---- the statistics of a picture ----

typedef struct {
    mp_obj_base_t base;
    int16_t stdev[3];  // of L, A and B
} stats_obj_t;

static mp_obj_t stats_l_stdev(mp_obj_t self) {
    return MP_OBJ_NEW_SMALL_INT(((stats_obj_t *)MP_OBJ_TO_PTR(self))->stdev[0]);
}
static MP_DEFINE_CONST_FUN_OBJ_1(stats_l_stdev_obj, stats_l_stdev);

static mp_obj_t stats_a_stdev(mp_obj_t self) {
    return MP_OBJ_NEW_SMALL_INT(((stats_obj_t *)MP_OBJ_TO_PTR(self))->stdev[1]);
}
static MP_DEFINE_CONST_FUN_OBJ_1(stats_a_stdev_obj, stats_a_stdev);

static mp_obj_t stats_b_stdev(mp_obj_t self) {
    return MP_OBJ_NEW_SMALL_INT(((stats_obj_t *)MP_OBJ_TO_PTR(self))->stdev[2]);
}
static MP_DEFINE_CONST_FUN_OBJ_1(stats_b_stdev_obj, stats_b_stdev);

static const mp_rom_map_elem_t stats_locals_table[] = {
    {MP_ROM_QSTR(MP_QSTR_l_stdev), MP_ROM_PTR(&stats_l_stdev_obj)},
    {MP_ROM_QSTR(MP_QSTR_a_stdev), MP_ROM_PTR(&stats_a_stdev_obj)},
    {MP_ROM_QSTR(MP_QSTR_b_stdev), MP_ROM_PTR(&stats_b_stdev_obj)},
};
static MP_DEFINE_CONST_DICT(stats_locals, stats_locals_table);

static MP_DEFINE_CONST_OBJ_TYPE(
    krux_stats_type, MP_QSTR_statistics, MP_TYPE_FLAG_NONE,
    locals_dict, &stats_locals);

// MaixPy's table (lab_tab.c): L, A and B of each RGB565 pixel value with
// its two bytes swapped, three entries a pixel.
extern int8_t lab_table(uint32_t idx);

// ---- the picture ----

krux_image_obj_t *krux_image_new(uint32_t w, uint32_t h, uint32_t bpp) {
    uint8_t *px = m_new(uint8_t, (size_t)w * h * bpp);
    krux_image_obj_t *self = mp_obj_malloc(krux_image_obj_t, &krux_image_type);
    self->w = w;
    self->h = h;
    self->bpp = bpp;
    self->px = px;
    return self;
}

krux_image_obj_t *krux_image_get(mp_obj_t in) {
    if (!mp_obj_is_type(in, &krux_image_type)) {
        mp_raise_TypeError(MP_ERROR_TEXT("not an image"));
    }
    return MP_OBJ_TO_PTR(in);
}

static mp_obj_t image_width(mp_obj_t self) {
    return MP_OBJ_NEW_SMALL_INT(krux_image_get(self)->w);
}
static MP_DEFINE_CONST_FUN_OBJ_1(image_width_obj, image_width);

static mp_obj_t image_height(mp_obj_t self) {
    return MP_OBJ_NEW_SMALL_INT(krux_image_get(self)->h);
}
static MP_DEFINE_CONST_FUN_OBJ_1(image_height_obj, image_height);

// to_bytes(): a copy of the pixels, low byte first. MaixPy's has the high
// byte first. Krux counts and hashes them, it does not read colours.
static mp_obj_t image_to_bytes(mp_obj_t self_in) {
    krux_image_obj_t *self = krux_image_get(self_in);
    return mp_obj_new_bytes(self->px, (size_t)self->w * self->h * self->bpp);
}
static MP_DEFINE_CONST_FUN_OBJ_1(image_to_bytes_obj, image_to_bytes);

// get_statistics(): the spread of L, A and B over the whole picture. One
// bin a value, and the result cut to a whole number, as MaixPy does both.
static mp_obj_t image_get_statistics(mp_obj_t self_in) {
    krux_image_obj_t *self = krux_image_get(self_in);
    if (self->bpp != 2) {
        mp_raise_ValueError(MP_ERROR_TEXT("only for RGB565"));
    }
    const uint16_t *px = (const uint16_t *)self->px;
    size_t count = (size_t)self->w * self->h;
    int64_t sum[3] = {0}, squares[3] = {0};
    for (size_t i = 0; i < count; i++) {
        uint32_t idx = 3 * (uint32_t)(uint16_t)((px[i] << 8) | (px[i] >> 8));
        for (int c = 0; c < 3; c++) {
            int32_t v = lab_table(idx + c);
            sum[c] += v;
            squares[c] += v * v;
        }
    }
    stats_obj_t *stats = mp_obj_malloc(stats_obj_t, &krux_stats_type);
    for (int c = 0; c < 3; c++) {
        double mean = (double)sum[c] / count;
        double variance = (double)squares[c] / count - mean * mean;
        stats->stdev[c] = variance > 0 ? (int16_t)sqrt(variance) : 0;
    }
    return MP_OBJ_FROM_PTR(stats);
}
static MP_DEFINE_CONST_FUN_OBJ_1(image_get_statistics_obj, image_get_statistics);

// find_qrcodes(find_inverted=False): a list of the codes read. As in
// MaixPy the payload is bytes when any part of the code is binary, and a
// str when it is not.
static mp_obj_t image_find_qrcodes(size_t n_args, const mp_obj_t *args, mp_map_t *kw_args) {
    static const mp_arg_t allowed[] = {
        {MP_QSTR_find_inverted, MP_ARG_KW_ONLY | MP_ARG_BOOL, {.u_bool = false}},
    };
    krux_image_obj_t *self = krux_image_get(args[0]);
    mp_arg_val_t vals[MP_ARRAY_SIZE(allowed)];
    mp_arg_parse_all(n_args - 1, args + 1, kw_args, MP_ARRAY_SIZE(allowed), allowed, vals);

    mp_obj_t found = mp_obj_new_list(0, NULL);
    uint8_t *grey = scan_begin(self->w, self->h);
    if (!grey) {
        return found;  // as MaixPy, which answers with an empty list
    }
    size_t count = (size_t)self->w * self->h;
    if (self->bpp == 2) {
        const uint16_t *px = (const uint16_t *)self->px;
        for (size_t i = 0; i < count; i++) {
            grey[i] = krux_grey_of(px[i]);
        }
    } else {
        memcpy(grey, self->px, count);
    }
    k_quirc_end(s_decoder, vals[0].u_bool);

    int codes = k_quirc_count(s_decoder);
    for (int i = 0; i < codes; i++) {
        if (k_quirc_decode(s_decoder, i, s_result) != K_QUIRC_SUCCESS || !s_result->valid) {
            continue;
        }
        const k_quirc_data_t *data = &s_result->data;
        // Kanji text is not UTF-8. mp_obj_new_str would refuse it, MaixPy
        // hands it over as it is, and so does this.
        mp_obj_t payload = mp_obj_new_str_copy(
            data->data_type & K_QUIRC_DATA_TYPE_BYTE ? &mp_type_bytes : &mp_type_str,
            data->payload, data->payload_len);
        qrcode_obj_t *code = mp_obj_malloc(qrcode_obj_t, &krux_qrcode_type);
        code->payload = payload;
        code->version = MP_OBJ_NEW_SMALL_INT(data->version);
        mp_obj_list_append(found, MP_OBJ_FROM_PTR(code));
    }
    return found;
}
static MP_DEFINE_CONST_FUN_OBJ_KW(image_find_qrcodes_obj, 1, image_find_qrcodes);

static const mp_rom_map_elem_t image_locals_table[] = {
    {MP_ROM_QSTR(MP_QSTR_width), MP_ROM_PTR(&image_width_obj)},
    {MP_ROM_QSTR(MP_QSTR_height), MP_ROM_PTR(&image_height_obj)},
    {MP_ROM_QSTR(MP_QSTR_to_bytes), MP_ROM_PTR(&image_to_bytes_obj)},
    {MP_ROM_QSTR(MP_QSTR_get_statistics), MP_ROM_PTR(&image_get_statistics_obj)},
    {MP_ROM_QSTR(MP_QSTR_find_qrcodes), MP_ROM_PTR(&image_find_qrcodes_obj)},
};
static MP_DEFINE_CONST_DICT(image_locals, image_locals_table);

MP_DEFINE_CONST_OBJ_TYPE(
    krux_image_type, MP_QSTR_Image, MP_TYPE_FLAG_NONE,
    locals_dict, &image_locals);

// ---- for board tests ----

// from_rgb565(w, h, pixels): a picture made from bytes
static mp_obj_t image_from_rgb565(mp_obj_t w_in, mp_obj_t h_in, mp_obj_t pixels) {
    mp_int_t w = mp_obj_get_int(w_in), h = mp_obj_get_int(h_in);
    mp_buffer_info_t buf;
    mp_get_buffer_raise(pixels, &buf, MP_BUFFER_READ);
    if (w < 1 || h < 1 || w > 640 || h > 640 || buf.len != (size_t)w * h * 2) {
        mp_raise_ValueError(MP_ERROR_TEXT("pixels do not match the size"));
    }
    krux_image_obj_t *self = krux_image_new(w, h, 2);
    memcpy(self->px, buf.buf, buf.len);
    return MP_OBJ_FROM_PTR(self);
}
static MP_DEFINE_CONST_FUN_OBJ_3(image_from_rgb565_obj, image_from_rgb565);

static const mp_rom_map_elem_t image_globals_table[] = {
    {MP_ROM_QSTR(MP_QSTR___name__), MP_ROM_QSTR(MP_QSTR_image)},
    {MP_ROM_QSTR(MP_QSTR_Image), MP_ROM_PTR(&krux_image_type)},
    {MP_ROM_QSTR(MP_QSTR_from_rgb565), MP_ROM_PTR(&image_from_rgb565_obj)},
};
static MP_DEFINE_CONST_DICT(image_globals, image_globals_table);

const mp_obj_module_t mp_module_image = {
    .base = {&mp_type_module},
    .globals = (mp_obj_dict_t *)&image_globals,
};
MP_REGISTER_MODULE(MP_QSTR_image, mp_module_image);
