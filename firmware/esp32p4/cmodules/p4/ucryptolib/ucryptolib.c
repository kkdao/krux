// ucryptolib for Krux on the ESP32-P4: AES in the four modes Krux's
// encryption uses, with the calls and the behaviour of the module MaixPy
// gives the K210 boards (moducryptolib_maix.c), on the P4's own AES engine
// through ESP-IDF.
//
// As on the K210 boards, every encrypt() and decrypt() call starts again
// from the IV the object was made with, GCM takes no extra data and keeps
// the first 4 bytes of its tag, and CTR is a 12 byte nonce followed by a 32
// bit counter that wraps on its own.

#include <string.h>

#include "py/obj.h"
#include "py/objstr.h"
#include "py/runtime.h"

#include "aes/esp_aes.h"
#include "aes/esp_aes_gcm.h"

enum {
    MODE_MIN = 0,
    MODE_GCM,
    MODE_CBC,
    MODE_ECB,
    MODE_CTR,
    MODE_MAX,
};

#define TAG_LEN 4

typedef struct _aes_obj_t {
    mp_obj_base_t base;
    uint8_t key[32];
    uint8_t key_len;
    uint8_t mode;
    uint8_t iv[16];
    uint8_t tag[TAG_LEN];
    bool has_tag;  // a GCM call has worked since the object was made
} aes_obj_t;

static void wipe(void *p, size_t n) {
    volatile uint8_t *v = p;
    while (n--) {
        *v++ = 0;
    }
}

static void check(int err) {
    if (err != 0) {
        mp_raise_msg_varg(&mp_type_OSError, MP_ERROR_TEXT("AES failed (%d)"), err);
    }
}

static mp_obj_t aes_make_new(const mp_obj_type_t *type, size_t n_args, size_t n_kw, const mp_obj_t *all_args) {
    enum { ARG_key, ARG_mode, ARG_iv, ARG_nonce, ARG_initial_value, ARG_mac_len };
    static const mp_arg_t allowed_args[] = {
        { MP_QSTR_key, MP_ARG_REQUIRED | MP_ARG_OBJ, {.u_obj = MP_OBJ_NULL} },
        { MP_QSTR_mode, MP_ARG_REQUIRED | MP_ARG_INT, {.u_int = 0} },
        { MP_QSTR_iv, MP_ARG_OBJ, {.u_rom_obj = MP_ROM_NONE} },
        { MP_QSTR_nonce, MP_ARG_KW_ONLY | MP_ARG_OBJ, {.u_rom_obj = MP_ROM_NONE} },
        { MP_QSTR_initial_value, MP_ARG_KW_ONLY | MP_ARG_OBJ, {.u_rom_obj = MP_ROM_INT(0)} },
        { MP_QSTR_mac_len, MP_ARG_KW_ONLY | MP_ARG_INT, {.u_int = TAG_LEN} },
    };
    mp_arg_val_t args[MP_ARRAY_SIZE(allowed_args)];
    mp_arg_parse_all_kw_array(n_args, n_kw, all_args, MP_ARRAY_SIZE(allowed_args), allowed_args, args);

    mp_buffer_info_t key;
    mp_get_buffer_raise(args[ARG_key].u_obj, &key, MP_BUFFER_READ);
    // this chip's engine has no AES-192
    if (key.len != 16 && key.len != 32) {
        mp_raise_ValueError(MP_ERROR_TEXT("key must be 16/32 bytes"));
    }
    mp_int_t mode = args[ARG_mode].u_int;
    if (mode <= MODE_MIN || mode >= MODE_MAX) {
        mp_raise_ValueError(MP_ERROR_TEXT("invalid mode"));
    }
    // The tag is 4 bytes, which is what Krux's encrypted files hold.
    if (mode == MODE_GCM) {
        if (args[ARG_mac_len].u_int != TAG_LEN) {
            mp_raise_ValueError(MP_ERROR_TEXT("only mac_len=4 is supported"));
        }
    } else if (args[ARG_mac_len].u_int != TAG_LEN) {
        mp_raise_ValueError(MP_ERROR_TEXT("mac_len is only valid for GCM mode"));
    }
    if (mode != MODE_CTR && args[ARG_nonce].u_obj != mp_const_none) {
        mp_raise_ValueError(MP_ERROR_TEXT("nonce is only valid for CTR mode"));
    }
    if (mode == MODE_GCM && args[ARG_iv].u_obj == mp_const_none) {
        mp_raise_ValueError(MP_ERROR_TEXT("GCM requires IV"));
    }

    uint8_t iv[16] = {0};
    if (mode == MODE_CTR) {
        if (args[ARG_nonce].u_obj != mp_const_none) {
            mp_buffer_info_t nonce;
            mp_get_buffer_raise(args[ARG_nonce].u_obj, &nonce, MP_BUFFER_READ);
            if (nonce.len != 12) {
                mp_raise_ValueError(MP_ERROR_TEXT("nonce must be 12 bytes"));
            }
            memcpy(iv, nonce.buf, 12);
            // any 32 bit value, which does not fit a small int here
            uint32_t counter = (uint32_t)mp_obj_get_int_truncated(args[ARG_initial_value].u_obj);
            iv[12] = counter >> 24;
            iv[13] = counter >> 16;
            iv[14] = counter >> 8;
            iv[15] = counter;
        } else if (args[ARG_iv].u_obj != mp_const_none) {
            mp_buffer_info_t ivinfo;
            mp_get_buffer_raise(args[ARG_iv].u_obj, &ivinfo, MP_BUFFER_READ);
            if (ivinfo.len != 16) {
                mp_raise_ValueError(MP_ERROR_TEXT("IV must be 16 bytes for CTR"));
            }
            memcpy(iv, ivinfo.buf, 16);
        } else {
            mp_raise_ValueError(MP_ERROR_TEXT("CTR requires nonce or IV"));
        }
    } else if (args[ARG_iv].u_obj != mp_const_none) {
        mp_buffer_info_t ivinfo;
        mp_get_buffer_raise(args[ARG_iv].u_obj, &ivinfo, MP_BUFFER_READ);
        size_t expected = mode == MODE_GCM ? 12 : mode == MODE_CBC ? 16 : 0;
        if (ivinfo.len != expected) {
            mp_raise_ValueError(MP_ERROR_TEXT("wrong IV length for mode"));
        }
        memcpy(iv, ivinfo.buf, ivinfo.len);
    }

    // The key is copied, and wiped when the object is collected.
    aes_obj_t *o = mp_obj_malloc_with_finaliser(aes_obj_t, type);
    memcpy(o->key, key.buf, key.len);
    o->key_len = key.len;
    o->mode = mode;
    memcpy(o->iv, iv, sizeof(iv));
    memset(o->tag, 0, sizeof(o->tag));
    o->has_tag = false;
    return MP_OBJ_FROM_PTR(o);
}

static int ctr_block(esp_aes_context *ctx, const uint8_t *nonce, uint32_t counter, uint8_t *stream) {
    uint8_t block[16];
    memcpy(block, nonce, 12);
    block[12] = counter >> 24;
    block[13] = counter >> 16;
    block[14] = counter >> 8;
    block[15] = counter;
    return esp_aes_crypt_ecb(ctx, ESP_AES_ENCRYPT, block, stream);
}

static mp_obj_t aes_run(size_t n_args, const mp_obj_t *args, bool encrypt) {
    aes_obj_t *self = MP_OBJ_TO_PTR(args[0]);
    mp_buffer_info_t in;
    mp_get_buffer_raise(args[1], &in, MP_BUFFER_READ);
    if (self->mode != MODE_GCM && self->mode != MODE_CTR && in.len % 16 != 0) {
        mp_raise_ValueError(MP_ERROR_TEXT("input length must be multiple of 16"));
    }

    // Everything is worked out into a buffer of its own first, so input and
    // output may be the same object.
    vstr_t vstr;
    vstr_init_len(&vstr, in.len);
    uint8_t *out = (uint8_t *)vstr.buf;
    const uint8_t *src = in.buf;
    mp_buffer_info_t dest = {0};
    if (n_args > 2) {
        mp_get_buffer_raise(args[2], &dest, MP_BUFFER_WRITE);
        if (dest.len < in.len) {
            mp_raise_ValueError(MP_ERROR_TEXT("output too small"));
        }
    }

    int err = 0;
    if (self->mode == MODE_GCM) {
        self->has_tag = false;
        uint8_t tag[16];
        esp_gcm_context gcm;
        esp_aes_gcm_init(&gcm);
        err = esp_aes_gcm_setkey(&gcm, 2 /* MBEDTLS_CIPHER_ID_AES */, self->key, self->key_len * 8);
        if (err == 0) {
            err = esp_aes_gcm_crypt_and_tag(&gcm, encrypt ? ESP_AES_ENCRYPT : ESP_AES_DECRYPT,
                in.len, self->iv, 12, NULL, 0, src, out, sizeof(tag), tag);
        }
        esp_aes_gcm_free(&gcm);
        if (err == 0) {
            memcpy(self->tag, tag, TAG_LEN);
            self->has_tag = true;
        }
        wipe(tag, sizeof(tag));
    } else {
        esp_aes_context ctx;
        esp_aes_init(&ctx);
        err = esp_aes_setkey(&ctx, self->key, self->key_len * 8);
        if (err == 0 && self->mode == MODE_CBC && in.len > 0) {
            uint8_t iv[16];
            memcpy(iv, self->iv, 16);
            err = esp_aes_crypt_cbc(&ctx, encrypt ? ESP_AES_ENCRYPT : ESP_AES_DECRYPT, in.len, iv, src, out);
        } else if (err == 0 && self->mode == MODE_ECB) {
            for (size_t i = 0; i < in.len && err == 0; i += 16) {
                err = esp_aes_crypt_ecb(&ctx, encrypt ? ESP_AES_ENCRYPT : ESP_AES_DECRYPT, src + i, out + i);
            }
        } else if (err == 0 && self->mode == MODE_CTR) {
            uint32_t counter = ((uint32_t)self->iv[12] << 24) | ((uint32_t)self->iv[13] << 16) |
                ((uint32_t)self->iv[14] << 8) | self->iv[15];
            uint8_t stream[16];
            for (size_t i = 0; i < in.len; i += 16, counter++) {
                err = ctr_block(&ctx, self->iv, counter, stream);
                if (err != 0) {
                    break;
                }
                for (size_t j = 0; j < 16 && i + j < in.len; j++) {
                    out[i + j] = src[i + j] ^ stream[j];
                }
            }
            wipe(stream, sizeof(stream));
        }
        esp_aes_free(&ctx);
    }
    if (err != 0) {
        wipe(out, in.len);
        vstr_clear(&vstr);
        check(err);
    }

    if (n_args > 2) {
        memcpy(dest.buf, out, in.len);
        wipe(out, in.len);
        vstr_clear(&vstr);
        return args[2];
    }
    return mp_obj_new_bytes_from_vstr(&vstr);
}

static mp_obj_t aes_encrypt(size_t n_args, const mp_obj_t *args) {
    return aes_run(n_args, args, true);
}
static MP_DEFINE_CONST_FUN_OBJ_VAR_BETWEEN(aes_encrypt_obj, 2, 3, aes_encrypt);

static mp_obj_t aes_decrypt(size_t n_args, const mp_obj_t *args) {
    return aes_run(n_args, args, false);
}
static MP_DEFINE_CONST_FUN_OBJ_VAR_BETWEEN(aes_decrypt_obj, 2, 3, aes_decrypt);

static void need_tag(const aes_obj_t *self) {
    if (!self->has_tag) {
        mp_raise_ValueError(MP_ERROR_TEXT("nothing was encrypted or decrypted yet"));
    }
}

// digest(): the 4 byte tag of the last GCM encrypt() or decrypt()
static mp_obj_t aes_digest(mp_obj_t self_in) {
    aes_obj_t *self = MP_OBJ_TO_PTR(self_in);
    if (self->mode != MODE_GCM) {
        mp_raise_ValueError(MP_ERROR_TEXT("tag is only available in GCM mode"));
    }
    need_tag(self);
    return mp_obj_new_bytes(self->tag, TAG_LEN);
}
static MP_DEFINE_CONST_FUN_OBJ_1(aes_digest_obj, aes_digest);

// verify(tag): raises ValueError unless tag is the tag of the last GCM call
static mp_obj_t aes_verify(mp_obj_t self_in, mp_obj_t tag_in) {
    aes_obj_t *self = MP_OBJ_TO_PTR(self_in);
    if (self->mode != MODE_GCM) {
        mp_raise_ValueError(MP_ERROR_TEXT("tag verification only available in GCM mode"));
    }
    need_tag(self);
    mp_buffer_info_t tag;
    mp_get_buffer_raise(tag_in, &tag, MP_BUFFER_READ);
    if (tag.len != TAG_LEN) {
        mp_raise_ValueError(MP_ERROR_TEXT("wrong tag length"));
    }
    uint8_t diff = 0;
    for (size_t i = 0; i < TAG_LEN; i++) {
        diff |= self->tag[i] ^ ((const uint8_t *)tag.buf)[i];
    }
    if (diff != 0) {
        mp_raise_ValueError(MP_ERROR_TEXT("tag verification failed"));
    }
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_2(aes_verify_obj, aes_verify);

static mp_obj_t aes_del(mp_obj_t self_in) {
    aes_obj_t *self = MP_OBJ_TO_PTR(self_in);
    wipe(self->key, sizeof(self->key));
    return mp_const_none;
}
static MP_DEFINE_CONST_FUN_OBJ_1(aes_del_obj, aes_del);

static const mp_rom_map_elem_t aes_locals_table[] = {
    { MP_ROM_QSTR(MP_QSTR_encrypt), MP_ROM_PTR(&aes_encrypt_obj) },
    { MP_ROM_QSTR(MP_QSTR_decrypt), MP_ROM_PTR(&aes_decrypt_obj) },
    { MP_ROM_QSTR(MP_QSTR_digest), MP_ROM_PTR(&aes_digest_obj) },
    { MP_ROM_QSTR(MP_QSTR_verify), MP_ROM_PTR(&aes_verify_obj) },
    { MP_ROM_QSTR(MP_QSTR___del__), MP_ROM_PTR(&aes_del_obj) },
};
static MP_DEFINE_CONST_DICT(aes_locals, aes_locals_table);

static MP_DEFINE_CONST_OBJ_TYPE(
    aes_type,
    MP_QSTR_aes,
    MP_TYPE_FLAG_NONE,
    make_new, aes_make_new,
    locals_dict, &aes_locals
    );

static const mp_rom_map_elem_t ucryptolib_globals_table[] = {
    { MP_ROM_QSTR(MP_QSTR___name__), MP_ROM_QSTR(MP_QSTR_ucryptolib) },
    { MP_ROM_QSTR(MP_QSTR_aes), MP_ROM_PTR(&aes_type) },
    { MP_ROM_QSTR(MP_QSTR_MODE_GCM), MP_ROM_INT(MODE_GCM) },
    { MP_ROM_QSTR(MP_QSTR_MODE_CBC), MP_ROM_INT(MODE_CBC) },
    { MP_ROM_QSTR(MP_QSTR_MODE_ECB), MP_ROM_INT(MODE_ECB) },
    { MP_ROM_QSTR(MP_QSTR_MODE_CTR), MP_ROM_INT(MODE_CTR) },
};
static MP_DEFINE_CONST_DICT(ucryptolib_globals, ucryptolib_globals_table);

const mp_obj_module_t mp_module_krux_ucryptolib = {
    .base = { &mp_type_module },
    .globals = (mp_obj_dict_t *)&ucryptolib_globals,
};
MP_REGISTER_MODULE(MP_QSTR_ucryptolib, mp_module_krux_ucryptolib);
