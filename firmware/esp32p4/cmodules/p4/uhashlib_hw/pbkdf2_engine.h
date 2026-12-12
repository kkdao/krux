#pragma once

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

// PBKDF2-HMAC-SHA256 on the chip's hash engine. False, with out wiped, when
// the engine does not agree with the software.
bool pbkdf2_sha256_engine(const uint8_t *password, size_t password_len, const uint8_t *salt,
    size_t salt_len, uint32_t iterations, uint8_t *out, size_t out_len);
