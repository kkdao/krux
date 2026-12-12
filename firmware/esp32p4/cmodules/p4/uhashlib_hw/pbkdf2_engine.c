// PBKDF2-HMAC-SHA256 on the ESP32-P4's hash engine.
//
// Every round of PBKDF2 is an HMAC of 32 bytes, which is two blocks of
// SHA-256 when the two states the key leads to are kept. ESP-IDF's PSA
// crypto sets up a whole HMAC for each round instead, and takes and gives
// back the engine several times in it, which made Krux's 100000 rounds
// very slow. Here the engine is taken once and only the two blocks are
// done.
//
// The first round is done in software, and the second one in both, so a
// wrong answer of the engine is found before it is used for a key.

#include "pbkdf2_engine.h"

#include <string.h>

#include "crypto/hmac.h"
#include "crypto/memzero.h"
#include "crypto/sha2.h"
#include "hal/sha_hal.h"
#include "sha/sha_core.h"

#define STATE_WORDS 8
#define BLOCK_WORDS 16

// The engine's words are the bytes of the message and of the hash in their
// order in memory, so nothing is swapped.
typedef union {
    uint8_t bytes[4 * BLOCK_WORDS];
    uint32_t words[BLOCK_WORDS];
} block_t;

typedef struct {
    block_t block;
    uint32_t inner[STATE_WORDS];
    uint32_t outer[STATE_WORDS];
    uint32_t u[STATE_WORDS];
    uint32_t t[STATE_WORDS];
    uint8_t check[SHA256_DIGEST_LENGTH];
    HMAC_SHA256_CTX hmac;
} work_t;

// The state after the key, with each byte of it changed by pad
static void key_state(block_t *block, const uint8_t *key, size_t key_len, uint8_t pad, uint32_t *state) {
    memset(block, 0, sizeof(*block));
    memcpy(block->bytes, key, key_len);
    for (size_t i = 0; i < sizeof(block->bytes); i++) {
        block->bytes[i] ^= pad;
    }
    sha_hal_hash_block(SHA2_256, block->words, BLOCK_WORDS, true);
    sha_hal_wait_idle();
    sha_hal_read_digest(SHA2_256, state);
}

// One more block after a kept state. out may be the start of the block.
static inline void next_block(uint32_t *state, const block_t *block, uint32_t *out) {
    sha_hal_write_digest(SHA2_256, state);
    sha_hal_hash_block(SHA2_256, block->words, BLOCK_WORDS, false);
    sha_hal_wait_idle();
    sha_hal_read_digest(SHA2_256, out);
}

bool pbkdf2_sha256_engine(const uint8_t *password, size_t password_len, const uint8_t *salt,
    size_t salt_len, uint32_t iterations, uint8_t *out, size_t out_len) {
    work_t w;
    uint8_t key[64];
    size_t key_len = password_len;
    bool good = true;
    memset(key, 0, sizeof(key));
    if (password_len > sizeof(key)) {
        sha256_Raw(password, password_len, key);
        key_len = SHA256_DIGEST_LENGTH;
    } else {
        memcpy(key, password, password_len);
    }
    for (uint32_t part = 1; good && (part - 1) * SHA256_DIGEST_LENGTH < out_len; part++) {
        uint8_t number[4] = {part >> 24, part >> 16, part >> 8, part};
        hmac_sha256_Init(&w.hmac, key, key_len);
        hmac_sha256_Update(&w.hmac, salt, salt_len);
        hmac_sha256_Update(&w.hmac, number, sizeof(number));
        hmac_sha256_Final(&w.hmac, (uint8_t *)w.u);
        memcpy(w.t, w.u, sizeof(w.t));
        if (iterations > 1) {
            hmac_sha256_oneline(key, key_len, (uint8_t *)w.u, sizeof(w.u), w.check);
            esp_sha_acquire_hardware();
            esp_sha_set_mode(SHA2_256);
            key_state(&w.block, key, key_len, 0x36, w.inner);
            key_state(&w.block, key, key_len, 0x5c, w.outer);
            // 32 bytes of hash, the end mark, and the length in bits of the
            // key's block and those 32 bytes
            memset(&w.block, 0, sizeof(w.block));
            memcpy(w.block.words, w.u, sizeof(w.u));
            w.block.bytes[32] = 0x80;
            w.block.bytes[62] = (64 + 32) * 8 >> 8;
            w.block.bytes[63] = (64 + 32) * 8 & 0xff;
            for (uint32_t i = 1; i < iterations; i++) {
                next_block(w.inner, &w.block, w.block.words);
                next_block(w.outer, &w.block, w.block.words);
                if (i == 1 && memcmp(w.block.words, w.check, sizeof(w.check)) != 0) {
                    good = false;
                    break;
                }
                for (size_t j = 0; j < STATE_WORDS; j++) {
                    w.t[j] ^= w.block.words[j];
                }
            }
            // nothing that leads to the key stays in the engine
            memset(&w.block, 0, sizeof(w.block));
            sha_hal_hash_block(SHA2_256, w.block.words, BLOCK_WORDS, true);
            sha_hal_wait_idle();
            esp_sha_release_hardware();
        }
        size_t done = (part - 1) * SHA256_DIGEST_LENGTH;
        size_t left = out_len - done;
        memcpy(out + done, w.t, left < sizeof(w.t) ? left : sizeof(w.t));
    }
    memzero(&w, sizeof(w));
    memzero(key, sizeof(key));
    if (!good) {
        memzero(out, out_len);
    }
    return good;
}
