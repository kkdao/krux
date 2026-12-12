// Krux's `sensor` module on the ESP32-P4 boards. It answers the calls Krux
// makes on MaixPy's, over the frames krux_camera.c streams.
//
// A picture lies as it does on the K210 boards: its long side along the
// screen's long side, so it is upright when `lcd` is turned to landscape
// and shows it. The sensor's own frame is upright on the portrait glass,
// so a picture is that frame turned a quarter, and turned over as well on a
// board whose sensor hands it out mirrored.
#include <string.h>

#include "py/mphal.h"
#include "py/obj.h"
#include "py/runtime.h"

#include "krux_board.h"
#include "krux_camera.h"
#include "krux_image.h"

#define SIZE_QVGA 0
#define SIZE_VGA 1
#define FORMAT_RGB565 2  // also the bytes a pixel takes
#define FORMAT_GREY 1

// The sensor's own light target when it starts.
#define LIGHT_DEFAULT 0x50

// What skip_frames() lets pass when it is not told, as in MaixPy.
#define SKIP_MS 300

static struct {
    bool started;  // a reset went through since power on
    uint8_t size, format;
    uint16_t w, h;
    bool hmirror, vflip;
    bool gamma, smooth;
    uint8_t light;
} s_set;

static void raise_camera(void) {
    mp_raise_msg_varg(&mp_type_OSError, MP_ERROR_TEXT("camera: %s"), krux_camera_error());
}

static void need_reset(void) {
    if (!s_set.started) {
        mp_raise_msg(&mp_type_OSError, MP_ERROR_TEXT("camera: not reset"));
    }
}

static void use_size(uint8_t size) {
    s_set.size = size;
    s_set.w = size == SIZE_VGA ? 640 : 320;
    s_set.h = size == SIZE_VGA ? 480 : 240;
}

static void start(void) {
    if (!krux_camera_start(krux_board_i2c_bus())) {
        raise_camera();
    }
    if (!krux_camera_gamma(s_set.gamma) || !krux_camera_light(s_set.light)) {
        raise_camera();
    }
}

// reset(freq=..., choice=...): starts the camera with every setting at its
// default. MaixPy's arguments are taken and not used.
static mp_obj_t sensor_reset(size_t n_args, const mp_obj_t *args, mp_map_t *kw_args) {
    (void)n_args;
    (void)args;
    (void)kw_args;
    s_set.started = false;
    use_size(SIZE_QVGA);
    s_set.format = FORMAT_RGB565;
    s_set.hmirror = s_set.vflip = false;
    s_set.gamma = true;
    s_set.smooth = false;
    s_set.light = LIGHT_DEFAULT;
    start();
    s_set.started = true;
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_KW(sensor_reset_obj, 0, sensor_reset);

// get_id(): the sensor this board is built with. reset() fails when it
// does not answer.
static mp_obj_t sensor_get_id(void) {
    need_reset();
    return MP_OBJ_NEW_SMALL_INT(KRUX_CAMERA_ID);
}
static MP_DEFINE_CONST_FUN_OBJ_0(sensor_get_id_obj, sensor_get_id);

static void stop(void) {
    krux_camera_stop();
    krux_image_scan_end();
}

// run(on)
static mp_obj_t sensor_run(mp_obj_t on) {
    if (mp_obj_is_true(on)) {
        need_reset();
        start();
    } else {
        stop();
    }
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_1(sensor_run_obj, sensor_run);

static mp_obj_t sensor_shutdown(void) {
    stop();
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_0(sensor_shutdown_obj, sensor_shutdown);

// set_framesize(QVGA or VGA). Both see the same part of the frame, VGA
// with twice the pixels. It undoes set_windowing().
static mp_obj_t sensor_set_framesize(mp_obj_t size_in) {
    mp_int_t size = mp_obj_get_int(size_in);
    if (size != SIZE_QVGA && size != SIZE_VGA) {
        mp_raise_ValueError(MP_ERROR_TEXT("QVGA or VGA"));
    }
    use_size(size);
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_1(sensor_set_framesize_obj, sensor_set_framesize);

// set_windowing((x, y, w, h)): pictures of w by h pixels, taken from the
// middle of the frame whatever x and y say. After VGA that is a zoom.
static mp_obj_t sensor_set_windowing(mp_obj_t window) {
    mp_obj_t *items;
    mp_obj_get_array_fixed_n(window, 4, &items);
    mp_int_t w = mp_obj_get_int(items[2]), h = mp_obj_get_int(items[3]);
    mp_int_t most_w = s_set.size == SIZE_VGA ? 640 : 320;
    mp_int_t most_h = s_set.size == SIZE_VGA ? 480 : 240;
    if (w < 16 || h < 16 || w > most_w || h > most_h) {
        mp_raise_ValueError(MP_ERROR_TEXT("window does not fit"));
    }
    s_set.w = w;
    s_set.h = h;
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_1(sensor_set_windowing_obj, sensor_set_windowing);

static mp_obj_t sensor_set_pixformat(mp_obj_t format_in) {
    mp_int_t format = mp_obj_get_int(format_in);
    if (format != FORMAT_RGB565 && format != FORMAT_GREY) {
        mp_raise_ValueError(MP_ERROR_TEXT("RGB565 or GRAYSCALE"));
    }
    s_set.format = format;
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_1(sensor_set_pixformat_obj, sensor_set_pixformat);

static mp_obj_t sensor_set_hmirror(mp_obj_t on) {
    s_set.hmirror = mp_obj_is_true(on);
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_1(sensor_set_hmirror_obj, sensor_set_hmirror);

static mp_obj_t sensor_set_vflip(mp_obj_t on) {
    s_set.vflip = mp_obj_is_true(on);
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_1(sensor_set_vflip_obj, sensor_set_vflip);

// skip_frames(): lets frames go by while the sensor settles on the light.
static mp_obj_t sensor_skip_frames(void) {
    if (!krux_camera_running()) {
        return mp_const_none;
    }
    mp_uint_t begin = mp_hal_ticks_ms();
    while (mp_hal_ticks_ms() - begin < SKIP_MS) {
        const uint8_t *px;
        uint32_t w, h;
        if (!krux_camera_grab(&px, &w, &h)) {
            raise_camera();
        }
        krux_camera_release();
        mp_handle_pending(true);
    }
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_0(sensor_skip_frames_obj, sensor_skip_frames);

// The mean colour of a box of n by n sensor pixels.
static inline uint16_t mean_of(const uint16_t *src, uint32_t stride, uint32_t n) {
    uint32_t r = 0, g = 0, b = 0;
    for (uint32_t y = 0; y < n; y++, src += stride) {
        for (uint32_t x = 0; x < n; x++) {
            uint32_t p = src[x];
            r += p >> 11;
            g += (p >> 5) & 0x3f;
            b += p & 0x1f;
        }
    }
    uint32_t half = n * n / 2;
    return (uint16_t)((((r + half) / (n * n)) << 11) | (((g + half) / (n * n)) << 5) |
                      ((b + half) / (n * n)));
}

// snapshot(): the newest frame as a picture Python owns.
static mp_obj_t sensor_snapshot(void) {
    need_reset();
    const uint32_t w = s_set.w, h = s_set.h;
    // Made with no frame held, so running out of memory cannot keep a
    // buffer from the camera.
    krux_image_obj_t *img = krux_image_new(w, h, s_set.format);
    const uint8_t *raw;
    uint32_t fw, fh;
    if (!krux_camera_grab(&raw, &fw, &fh)) {
        raise_camera();
    }
    const uint16_t *frame = (const uint16_t *)raw;
    // Sensor pixels a picture pixel covers, doubled to stay a whole number:
    // 6 for QVGA and 3 for VGA with a frame 960 high, 4 and 2 with one 728
    // high. The picture's long side runs down the frame.
    const uint32_t step2 = 2 * fh / (s_set.size == SIZE_VGA ? 640 : 320);
    if (step2 < 2 || w * step2 > 2 * fh || h * step2 > 2 * fw) {
        krux_camera_release();
        mp_raise_msg(&mp_type_OSError, MP_ERROR_TEXT("camera: frame too small"));
    }
    const uint32_t box = s_set.smooth ? (step2 + 1) / 2 : 1;
    const uint32_t top2 = fh - w * step2 / 2, left2 = fw - h * step2 / 2;
    for (uint32_t i = 0; i < w; i++) {
        const uint16_t *row = frame + (size_t)((top2 + i * step2) / 2) * fw;
        const uint32_t x = s_set.hmirror ? w - 1 - i : i;
        for (uint32_t j = 0; j < h; j++) {
            const uint16_t *src = row + (left2 + j * step2) / 2;
            uint16_t p = box == 1 ? *src : mean_of(src, fw, box);
            // turned a quarter: left to right on the glass is bottom to top
            // in the picture
            const uint32_t y = s_set.vflip != KRUX_CAMERA_MIRRORED ? j : h - 1 - j;
            if (img->bpp == 2) {
                ((uint16_t *)img->px)[y * w + x] = p;
            } else {
                img->px[y * w + x] = krux_grey_of(p);
            }
        }
    }
    krux_camera_release();
    return MP_OBJ_FROM_PTR(img);
}
static MP_DEFINE_CONST_FUN_OBJ_0(sensor_snapshot_obj, sensor_snapshot);

// ---- calls MaixPy does not have ----

// light(level): how bright the sensor's own exposure control makes the
// frame, 2 to 235. Lower shortens the exposure.
static mp_obj_t sensor_light(mp_obj_t level_in) {
    mp_int_t level = mp_obj_get_int(level_in);
    if (level < 2 || level > 235) {
        mp_raise_ValueError(MP_ERROR_TEXT("2 to 235"));
    }
    need_reset();
    s_set.light = level;
    if (krux_camera_running() && !krux_camera_light(level)) {
        raise_camera();
    }
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_1(sensor_light_obj, sensor_light);

// smooth(on): each picture pixel is the mean of the sensor pixels it
// covers, which takes the noise out of a QR code. Off, it is one of them
// as it came, noise and all, which is what entropy is made from.
static mp_obj_t sensor_smooth(mp_obj_t on) {
    s_set.smooth = mp_obj_is_true(on);
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_1(sensor_smooth_obj, sensor_smooth);

static mp_obj_t sensor_gamma(mp_obj_t on) {
    need_reset();
    s_set.gamma = mp_obj_is_true(on);
    if (krux_camera_running() && !krux_camera_gamma(s_set.gamma)) {
        raise_camera();
    }
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_1(sensor_gamma_obj, sensor_gamma);

// frame_bytes() -> (width, height, RGB565 bytes): the sensor's whole frame,
// a copy Python owns. For board tests.
static mp_obj_t sensor_frame_bytes(void) {
    const uint8_t *px;
    uint32_t w, h;
    if (!krux_camera_grab(&px, &w, &h)) {
        raise_camera();
    }
    krux_camera_release();
    // The size is known now. The copy is allocated with no frame held, so
    // running out of memory cannot leave a buffer out of the queue.
    vstr_t vstr;
    vstr_init_len(&vstr, (size_t)w * h * 2);
    if (!krux_camera_grab(&px, &w, &h)) {
        vstr_clear(&vstr);
        raise_camera();
    }
    memcpy(vstr.buf, px, vstr.len);
    krux_camera_release();
    mp_obj_t items[3] = {mp_obj_new_int_from_uint(w), mp_obj_new_int_from_uint(h),
                         mp_obj_new_bytes_from_vstr(&vstr)};
    return mp_obj_new_tuple(3, items);
}
static MP_DEFINE_CONST_FUN_OBJ_0(sensor_frame_bytes_obj, sensor_frame_bytes);

static const mp_rom_map_elem_t sensor_globals_table[] = {
    {MP_ROM_QSTR(MP_QSTR___name__), MP_ROM_QSTR(MP_QSTR_sensor)},
    {MP_ROM_QSTR(MP_QSTR_reset), MP_ROM_PTR(&sensor_reset_obj)},
    {MP_ROM_QSTR(MP_QSTR_get_id), MP_ROM_PTR(&sensor_get_id_obj)},
    {MP_ROM_QSTR(MP_QSTR_run), MP_ROM_PTR(&sensor_run_obj)},
    {MP_ROM_QSTR(MP_QSTR_shutdown), MP_ROM_PTR(&sensor_shutdown_obj)},
    {MP_ROM_QSTR(MP_QSTR_snapshot), MP_ROM_PTR(&sensor_snapshot_obj)},
    {MP_ROM_QSTR(MP_QSTR_skip_frames), MP_ROM_PTR(&sensor_skip_frames_obj)},
    {MP_ROM_QSTR(MP_QSTR_set_framesize), MP_ROM_PTR(&sensor_set_framesize_obj)},
    {MP_ROM_QSTR(MP_QSTR_set_windowing), MP_ROM_PTR(&sensor_set_windowing_obj)},
    {MP_ROM_QSTR(MP_QSTR_set_pixformat), MP_ROM_PTR(&sensor_set_pixformat_obj)},
    {MP_ROM_QSTR(MP_QSTR_set_hmirror), MP_ROM_PTR(&sensor_set_hmirror_obj)},
    {MP_ROM_QSTR(MP_QSTR_set_vflip), MP_ROM_PTR(&sensor_set_vflip_obj)},
    {MP_ROM_QSTR(MP_QSTR_light), MP_ROM_PTR(&sensor_light_obj)},
    {MP_ROM_QSTR(MP_QSTR_smooth), MP_ROM_PTR(&sensor_smooth_obj)},
    {MP_ROM_QSTR(MP_QSTR_gamma), MP_ROM_PTR(&sensor_gamma_obj)},
    {MP_ROM_QSTR(MP_QSTR_frame_bytes), MP_ROM_PTR(&sensor_frame_bytes_obj)},
    {MP_ROM_QSTR(MP_QSTR_QVGA), MP_ROM_INT(SIZE_QVGA)},
    {MP_ROM_QSTR(MP_QSTR_VGA), MP_ROM_INT(SIZE_VGA)},
    {MP_ROM_QSTR(MP_QSTR_RGB565), MP_ROM_INT(FORMAT_RGB565)},
    {MP_ROM_QSTR(MP_QSTR_GRAYSCALE), MP_ROM_INT(FORMAT_GREY)},
};
static MP_DEFINE_CONST_DICT(sensor_globals, sensor_globals_table);

const mp_obj_module_t mp_module_sensor = {
    .base = {&mp_type_module},
    .globals = (mp_obj_dict_t *)&sensor_globals,
};
MP_REGISTER_MODULE(MP_QSTR_sensor, mp_module_sensor);
