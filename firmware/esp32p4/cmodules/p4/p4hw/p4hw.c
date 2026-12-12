// `p4hw`: the little of the board that Krux's Python reaches straight for
// on the ESP32-P4 boards.
//
//  - I2C(): the bus the touch chip, the power chip and the camera share,
//    with the two calls Krux's own Python drivers make on MaixPy's I2C.
//    The camera driver holds the same bus, so Python must not open a
//    second one on these pins with machine.I2C.
//  - backlight(percent)
#include <string.h>

#include "py/mperrno.h"
#include "py/obj.h"
#include "py/runtime.h"

#include "driver/i2c_master.h"

#include "krux_board.h"

#define I2C_SPEED_HZ 400000
#define I2C_TIMEOUT_MS 50
#define MAX_DEVICES 4

typedef struct {
    mp_obj_base_t base;
} p4hw_i2c_obj_t;

// One handle a device address, made on first use and kept.
static struct {
    uint16_t addr;
    i2c_master_dev_handle_t dev;
} s_devices[MAX_DEVICES];

static i2c_master_dev_handle_t device(mp_int_t addr) {
    i2c_master_bus_handle_t bus = krux_board_i2c_bus();
    if (!bus) {
        mp_raise_OSError(MP_ENODEV);
    }
    int free_slot = -1;
    for (int i = 0; i < MAX_DEVICES; i++) {
        if (s_devices[i].dev && s_devices[i].addr == addr) {
            return s_devices[i].dev;
        }
        if (!s_devices[i].dev && free_slot < 0) {
            free_slot = i;
        }
    }
    if (free_slot < 0 || addr < 0 || addr > 0x7f) {
        mp_raise_ValueError(MP_ERROR_TEXT("I2C address"));
    }
    i2c_device_config_t cfg = {.dev_addr_length = I2C_ADDR_BIT_LEN_7,
                               .device_address = (uint16_t)addr,
                               .scl_speed_hz = I2C_SPEED_HZ};
    i2c_master_dev_handle_t dev = NULL;
    if (i2c_master_bus_add_device(bus, &cfg, &dev) != ESP_OK) {
        mp_raise_OSError(MP_EIO);
    }
    s_devices[free_slot].addr = (uint16_t)addr;
    s_devices[free_slot].dev = dev;
    return dev;
}

static mp_obj_t p4hw_i2c_make_new(const mp_obj_type_t *type, size_t n_args, size_t n_kw,
    const mp_obj_t *args) {
    (void)args;
    mp_arg_check_num(n_args, n_kw, 0, 0, false);
    if (!krux_board_i2c_bus()) {
        mp_raise_OSError(MP_ENODEV);
    }
    return MP_OBJ_FROM_PTR(mp_obj_malloc(p4hw_i2c_obj_t, type));
}

// Writes the register's number, which mem_size says has 8 bits or 16, and
// returns how many bytes that took.
static size_t put_register(uint8_t *out, mp_obj_t reg_in, mp_map_t *kw_args) {
    mp_map_elem_t *e = mp_map_lookup(kw_args, MP_OBJ_NEW_QSTR(MP_QSTR_mem_size), MP_MAP_LOOKUP);
    mp_int_t bits = e ? mp_obj_get_int(e->value) : 8;
    mp_int_t reg = mp_obj_get_int(reg_in);
    if (bits == 8) {
        out[0] = (uint8_t)reg;
        return 1;
    }
    if (bits != 16) {
        mp_raise_ValueError(MP_ERROR_TEXT("mem_size must be 8 or 16"));
    }
    out[0] = (uint8_t)(reg >> 8);
    out[1] = (uint8_t)reg;
    return 2;
}

// readfrom_mem(addr, reg, n, mem_size=8) -> bytes
static mp_obj_t p4hw_i2c_readfrom_mem(size_t n_args, const mp_obj_t *args, mp_map_t *kw_args) {
    (void)n_args;
    i2c_master_dev_handle_t dev = device(mp_obj_get_int(args[1]));
    uint8_t reg[2];
    size_t reg_len = put_register(reg, args[2], kw_args);
    mp_int_t n = mp_obj_get_int(args[3]);
    if (n < 1 || n > 64) {
        mp_raise_ValueError(MP_ERROR_TEXT("1 to 64 bytes"));
    }
    uint8_t buf[64];
    if (i2c_master_transmit_receive(dev, reg, reg_len, buf, (size_t)n, I2C_TIMEOUT_MS) != ESP_OK) {
        mp_raise_OSError(MP_EIO);
    }
    return mp_obj_new_bytes(buf, (size_t)n);
}
static MP_DEFINE_CONST_FUN_OBJ_KW(p4hw_i2c_readfrom_mem_obj, 4, p4hw_i2c_readfrom_mem);

// writeto_mem(addr, reg, data, mem_size=8). `data` is one number or bytes.
static mp_obj_t p4hw_i2c_writeto_mem(size_t n_args, const mp_obj_t *args, mp_map_t *kw_args) {
    (void)n_args;
    i2c_master_dev_handle_t dev = device(mp_obj_get_int(args[1]));
    uint8_t buf[2 + 32];
    const size_t reg_len = put_register(buf, args[2], kw_args);
    size_t len;
    if (mp_obj_is_int(args[3])) {
        buf[reg_len] = (uint8_t)mp_obj_get_int(args[3]);
        len = 1;
    } else {
        mp_buffer_info_t data;
        mp_get_buffer_raise(args[3], &data, MP_BUFFER_READ);
        if (data.len > 32) {
            mp_raise_ValueError(MP_ERROR_TEXT("at most 32 bytes"));
        }
        memcpy(buf + reg_len, data.buf, data.len);
        len = data.len;
    }
    if (i2c_master_transmit(dev, buf, reg_len + len, I2C_TIMEOUT_MS) != ESP_OK) {
        mp_raise_OSError(MP_EIO);
    }
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_KW(p4hw_i2c_writeto_mem_obj, 4, p4hw_i2c_writeto_mem);

// scan() -> the addresses that answer
static mp_obj_t p4hw_i2c_scan(mp_obj_t self) {
    (void)self;
    i2c_master_bus_handle_t bus = krux_board_i2c_bus();
    mp_obj_t found = mp_obj_new_list(0, NULL);
    for (int addr = 0x08; addr < 0x78; addr++) {
        if (i2c_master_probe(bus, (uint16_t)addr, I2C_TIMEOUT_MS) == ESP_OK) {
            mp_obj_list_append(found, MP_OBJ_NEW_SMALL_INT(addr));
        }
    }
    return found;
}
static MP_DEFINE_CONST_FUN_OBJ_1(p4hw_i2c_scan_obj, p4hw_i2c_scan);

static const mp_rom_map_elem_t p4hw_i2c_locals_table[] = {
    {MP_ROM_QSTR(MP_QSTR_readfrom_mem), MP_ROM_PTR(&p4hw_i2c_readfrom_mem_obj)},
    {MP_ROM_QSTR(MP_QSTR_writeto_mem), MP_ROM_PTR(&p4hw_i2c_writeto_mem_obj)},
    {MP_ROM_QSTR(MP_QSTR_scan), MP_ROM_PTR(&p4hw_i2c_scan_obj)},
};
static MP_DEFINE_CONST_DICT(p4hw_i2c_locals, p4hw_i2c_locals_table);

static MP_DEFINE_CONST_OBJ_TYPE(
    p4hw_i2c_type,
    MP_QSTR_I2C,
    MP_TYPE_FLAG_NONE,
    make_new, p4hw_i2c_make_new,
    locals_dict, &p4hw_i2c_locals
    );

// backlight(percent), 0 to 100
static mp_obj_t p4hw_backlight(mp_obj_t pct_in) {
    mp_int_t pct = mp_obj_get_int(pct_in);
    if (pct < 0 || pct > 100) {
        mp_raise_ValueError(MP_ERROR_TEXT("0 to 100"));
    }
    krux_board_backlight_level((int)pct);
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_1(p4hw_backlight_obj, p4hw_backlight);

static const mp_rom_map_elem_t p4hw_globals_table[] = {
    {MP_ROM_QSTR(MP_QSTR___name__), MP_ROM_QSTR(MP_QSTR_p4hw)},
    {MP_ROM_QSTR(MP_QSTR_I2C), MP_ROM_PTR(&p4hw_i2c_type)},
    {MP_ROM_QSTR(MP_QSTR_backlight), MP_ROM_PTR(&p4hw_backlight_obj)},
};
static MP_DEFINE_CONST_DICT(p4hw_globals, p4hw_globals_table);

const mp_obj_module_t mp_module_p4hw = {
    .base = {&mp_type_module},
    .globals = (mp_obj_dict_t *)&p4hw_globals,
};
MP_REGISTER_MODULE(MP_QSTR_p4hw, mp_module_p4hw);
