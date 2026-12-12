// uhashlib_hw for Krux on the ESP32-P4: SHA-256 and PBKDF2-HMAC-SHA256 on
// the chip's own hash engine, through ESP-IDF's PSA crypto. On the K210
// boards MaixPy gives Krux the same two names over that chip's engine.
//
// Krux's hashlib is a separate, software implementation, and Krux's Test
// Suite checks one against the other.

#include <string.h>

#include "py/obj.h"
#include "py/runtime.h"

#include "psa/crypto.h"

typedef struct _sha256_obj_t {
    mp_obj_base_t base;
    psa_hash_operation_t op;
    bool done;
    uint8_t out[32];
} sha256_obj_t;

static void check(psa_status_t status) {
    if (status != PSA_SUCCESS) {
        mp_raise_msg_varg(&mp_type_OSError, MP_ERROR_TEXT("hash engine failed (%d)"), (int)status);
    }
}

static mp_obj_t sha256_update(mp_obj_t self_in, mp_obj_t arg) {
    sha256_obj_t *self = MP_OBJ_TO_PTR(self_in);
    if (self->done) {
        mp_raise_ValueError(MP_ERROR_TEXT("hash is final"));
    }
    mp_buffer_info_t buf;
    mp_get_buffer_raise(arg, &buf, MP_BUFFER_READ);
    check(psa_hash_update(&self->op, buf.buf, buf.len));
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_2(sha256_update_obj, sha256_update);

static mp_obj_t sha256_make_new(const mp_obj_type_t *type, size_t n_args, size_t n_kw, const mp_obj_t *args) {
    mp_arg_check_num(n_args, n_kw, 0, 1, false);
    sha256_obj_t *o = mp_obj_malloc_with_finaliser(sha256_obj_t, type);
    o->op = psa_hash_operation_init();
    o->done = false;
    check(psa_hash_setup(&o->op, PSA_ALG_SHA_256));
    if (n_args == 1) {
        sha256_update(MP_OBJ_FROM_PTR(o), args[0]);
    }
    return MP_OBJ_FROM_PTR(o);
}

static mp_obj_t sha256_digest(mp_obj_t self_in) {
    sha256_obj_t *self = MP_OBJ_TO_PTR(self_in);
    if (!self->done) {
        size_t len = 0;
        psa_status_t status = psa_hash_finish(&self->op, self->out, sizeof(self->out), &len);
        if (status != PSA_SUCCESS) {
            psa_hash_abort(&self->op);
        }
        check(status);
        self->done = true;
    }
    return mp_obj_new_bytes(self->out, sizeof(self->out));
}
static MP_DEFINE_CONST_FUN_OBJ_1(sha256_digest_obj, sha256_digest);

static mp_obj_t sha256_del(mp_obj_t self_in) {
    sha256_obj_t *self = MP_OBJ_TO_PTR(self_in);
    if (!self->done) {
        psa_hash_abort(&self->op);
        self->done = true;
    }
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_1(sha256_del_obj, sha256_del);

static const mp_rom_map_elem_t sha256_locals_table[] = {
    { MP_ROM_QSTR(MP_QSTR_update), MP_ROM_PTR(&sha256_update_obj) },
    { MP_ROM_QSTR(MP_QSTR_digest), MP_ROM_PTR(&sha256_digest_obj) },
    { MP_ROM_QSTR(MP_QSTR___del__), MP_ROM_PTR(&sha256_del_obj) },
};
static MP_DEFINE_CONST_DICT(sha256_locals, sha256_locals_table);

static MP_DEFINE_CONST_OBJ_TYPE(
    sha256_type,
    MP_QSTR_sha256,
    MP_TYPE_FLAG_NONE,
    make_new, sha256_make_new,
    locals_dict, &sha256_locals
    );

// pbkdf2_hmac_sha256(password, salt, iterations, dklen=32), with the limits
// MaixPy's has.
static mp_obj_t pbkdf2_hmac_sha256(size_t n_args, const mp_obj_t *pos_args, mp_map_t *kw_args) {
    enum { ARG_password, ARG_salt, ARG_iterations, ARG_dklen };
    static const mp_arg_t allowed_args[] = {
        { MP_QSTR_password, MP_ARG_OBJ | MP_ARG_REQUIRED, {.u_obj = MP_OBJ_NULL} },
        { MP_QSTR_salt, MP_ARG_OBJ | MP_ARG_REQUIRED, {.u_obj = MP_OBJ_NULL} },
        { MP_QSTR_iterations, MP_ARG_INT | MP_ARG_REQUIRED, {.u_int = 0} },
        { MP_QSTR_dklen, MP_ARG_INT, {.u_int = 32} },
    };
    mp_arg_val_t args[MP_ARRAY_SIZE(allowed_args)];
    mp_arg_parse_all(n_args, pos_args, kw_args, MP_ARRAY_SIZE(allowed_args), allowed_args, args);

    mp_buffer_info_t password, salt;
    mp_get_buffer_raise(args[ARG_password].u_obj, &password, MP_BUFFER_READ);
    mp_get_buffer_raise(args[ARG_salt].u_obj, &salt, MP_BUFFER_READ);
    mp_int_t iterations = args[ARG_iterations].u_int;
    mp_int_t dklen = args[ARG_dklen].u_int;
    if (iterations < 1) {
        mp_raise_ValueError(MP_ERROR_TEXT("iterations must be >= 1"));
    }
    if (dklen < 1) {
        mp_raise_ValueError(MP_ERROR_TEXT("dklen must be >= 1"));
    }
    if (iterations > 2000000) {
        mp_raise_ValueError(MP_ERROR_TEXT("iterations too large (max 2000000)"));
    }
    if (dklen > 1024) {
        mp_raise_ValueError(MP_ERROR_TEXT("dklen too large (max 1024)"));
    }
    if (salt.len > 1024) {
        mp_raise_ValueError(MP_ERROR_TEXT("salt too large (max 1024 bytes)"));
    }

    vstr_t vstr;
    vstr_init_len(&vstr, dklen);
    psa_key_derivation_operation_t op = psa_key_derivation_operation_init();
    psa_status_t status = psa_key_derivation_setup(&op, PSA_ALG_PBKDF2_HMAC(PSA_ALG_SHA_256));
    if (status == PSA_SUCCESS) {
        status = psa_key_derivation_input_integer(&op, PSA_KEY_DERIVATION_INPUT_COST, (uint64_t)iterations);
    }
    if (status == PSA_SUCCESS) {
        status = psa_key_derivation_input_bytes(&op, PSA_KEY_DERIVATION_INPUT_SALT, salt.buf, salt.len);
    }
    if (status == PSA_SUCCESS) {
        status = psa_key_derivation_input_bytes(&op, PSA_KEY_DERIVATION_INPUT_PASSWORD, password.buf, password.len);
    }
    if (status == PSA_SUCCESS) {
        status = psa_key_derivation_output_bytes(&op, (uint8_t *)vstr.buf, dklen);
    }
    psa_key_derivation_abort(&op);
    if (status != PSA_SUCCESS) {
        memset(vstr.buf, 0, dklen);
        vstr_clear(&vstr);
        check(status);
    }
    return mp_obj_new_bytes_from_vstr(&vstr);
}
static MP_DEFINE_CONST_FUN_OBJ_KW(pbkdf2_hmac_sha256_obj, 3, pbkdf2_hmac_sha256);

static const mp_rom_map_elem_t uhashlib_hw_globals_table[] = {
    { MP_ROM_QSTR(MP_QSTR___name__), MP_ROM_QSTR(MP_QSTR_uhashlib_hw) },
    { MP_ROM_QSTR(MP_QSTR_sha256), MP_ROM_PTR(&sha256_type) },
    { MP_ROM_QSTR(MP_QSTR_pbkdf2_hmac_sha256), MP_ROM_PTR(&pbkdf2_hmac_sha256_obj) },
};
static MP_DEFINE_CONST_DICT(uhashlib_hw_globals, uhashlib_hw_globals_table);

const mp_obj_module_t mp_module_krux_uhashlib_hw = {
    .base = { &mp_type_module },
    .globals = (mp_obj_dict_t *)&uhashlib_hw_globals,
};
MP_REGISTER_MODULE(MP_QSTR_uhashlib_hw, mp_module_krux_uhashlib_hw);
