# hashlib and hmac as embit and Krux use them: SHA-1, SHA-256, SHA-512,
# RIPEMD-160, PBKDF2 and HMAC. MicroPython's own hashlib is switched off
# in the board's mpconfigboard.h so the two do not collide.
add_library(usermod_krux_uhashlib INTERFACE)

set(KRUX_UHASHLIB ${KRUX_MAIXPY_SRC}/uhashlib)

target_sources(usermod_krux_uhashlib INTERFACE
    ${CMAKE_CURRENT_LIST_DIR}/hashlib.c
    ${CMAKE_CURRENT_LIST_DIR}/uhmac.c
    ${KRUX_UHASHLIB}/crypto/ripemd160.c
    ${CMAKE_CURRENT_LIST_DIR}/sha2_wrap.c
    ${KRUX_UHASHLIB}/crypto/hmac.c
    ${KRUX_UHASHLIB}/crypto/pbkdf2.c
    ${KRUX_UHASHLIB}/crypto/memzero.c
)

target_include_directories(usermod_krux_uhashlib INTERFACE
    ${KRUX_UHASHLIB}
    ${KRUX_UHASHLIB}/crypto
)

target_link_libraries(usermod INTERFACE usermod_krux_uhashlib)
