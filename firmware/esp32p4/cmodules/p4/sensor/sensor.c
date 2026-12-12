// Krux's `sensor` module on the ESP32-P4 boards, first cut: start the
// camera and hand one whole frame to Python as bytes.
#include <string.h>

#include "py/obj.h"
#include "py/runtime.h"

#include "krux_board.h"
#include "krux_camera.h"

static void raise_camera(void) {
    mp_raise_msg_varg(&mp_type_OSError, MP_ERROR_TEXT("camera: %s"), krux_camera_error());
}

// reset(freq=..., choice=...): MaixPy's arguments are taken and not used
static mp_obj_t sensor_reset(size_t n_args, const mp_obj_t *args, mp_map_t *kw_args) {
    if (!krux_camera_start(krux_board_i2c_bus())) {
        raise_camera();
    }
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_KW(sensor_reset_obj, 0, sensor_reset);

// frame_bytes() -> (width, height, RGB565 bytes), a copy Python owns.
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

// small_frame(n) -> (width, height, RGB565 bytes): every n-th pixel of every
// n-th row of the newest frame, a copy Python owns.
static mp_obj_t sensor_small_frame(mp_obj_t n_in) {
    mp_int_t n = mp_obj_get_int(n_in);
    if (n < 1 || n > 16) {
        mp_raise_ValueError(MP_ERROR_TEXT("1 to 16"));
    }
    const uint8_t *px;
    uint32_t w, h;
    if (!krux_camera_grab(&px, &w, &h)) {
        raise_camera();
    }
    krux_camera_release();
    uint32_t ow = w / n, oh = h / n;
    vstr_t vstr;
    vstr_init_len(&vstr, (size_t)ow * oh * 2);
    if (!krux_camera_grab(&px, &w, &h)) {
        vstr_clear(&vstr);
        raise_camera();
    }
    const uint16_t *src = (const uint16_t *)px;
    uint16_t *dst = (uint16_t *)vstr.buf;
    for (uint32_t y = 0; y < oh; y++) {
        const uint16_t *row = src + (size_t)y * n * w;
        for (uint32_t x = 0; x < ow; x++) {
            *dst++ = row[x * n];
        }
    }
    krux_camera_release();
    mp_obj_t items[3] = {mp_obj_new_int_from_uint(ow), mp_obj_new_int_from_uint(oh),
                         mp_obj_new_bytes_from_vstr(&vstr)};
    return mp_obj_new_tuple(3, items);
}
static MP_DEFINE_CONST_FUN_OBJ_1(sensor_small_frame_obj, sensor_small_frame);

static mp_obj_t sensor_gamma(mp_obj_t on) {
    if (!krux_camera_gamma(mp_obj_is_true(on))) {
        raise_camera();
    }
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_1(sensor_gamma_obj, sensor_gamma);

static mp_obj_t sensor_shutdown(void) {
    krux_camera_stop();
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_0(sensor_shutdown_obj, sensor_shutdown);

static const mp_rom_map_elem_t sensor_globals_table[] = {
    {MP_ROM_QSTR(MP_QSTR___name__), MP_ROM_QSTR(MP_QSTR_sensor)},
    {MP_ROM_QSTR(MP_QSTR_reset), MP_ROM_PTR(&sensor_reset_obj)},
    {MP_ROM_QSTR(MP_QSTR_frame_bytes), MP_ROM_PTR(&sensor_frame_bytes_obj)},
    {MP_ROM_QSTR(MP_QSTR_small_frame), MP_ROM_PTR(&sensor_small_frame_obj)},
    {MP_ROM_QSTR(MP_QSTR_gamma), MP_ROM_PTR(&sensor_gamma_obj)},
    {MP_ROM_QSTR(MP_QSTR_shutdown), MP_ROM_PTR(&sensor_shutdown_obj)},
};
static MP_DEFINE_CONST_DICT(sensor_globals, sensor_globals_table);

const mp_obj_module_t mp_module_sensor = {
    .base = {&mp_type_module},
    .globals = (mp_obj_dict_t *)&sensor_globals,
};
MP_REGISTER_MODULE(MP_QSTR_sensor, mp_module_sensor);
