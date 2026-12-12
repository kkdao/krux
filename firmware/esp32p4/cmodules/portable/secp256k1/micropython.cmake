# secp256k1: bitcoin-core's library with the binding embit calls.
add_library(usermod_krux_secp256k1 INTERFACE)

set(KRUX_SECP256K1_LIB ${KRUX_MAIXPY_SRC}/secp256k1/secp256k1)

target_sources(usermod_krux_secp256k1 INTERFACE
    ${CMAKE_CURRENT_LIST_DIR}/libsecp256k1.c
    ${CMAKE_CURRENT_LIST_DIR}/ext_callbacks.c
    ${CMAKE_CURRENT_LIST_DIR}/secp256k1_wrap.c
    ${KRUX_SECP256K1_LIB}/src/precomputed_ecmult.c
    ${KRUX_SECP256K1_LIB}/src/precomputed_ecmult_gen.c
)

target_include_directories(usermod_krux_secp256k1 INTERFACE
    ${KRUX_SECP256K1_LIB}
)

# The same settings as MaixPy's build: only the modules the binding uses,
# the smallest tables the library ships already computed, and callbacks
# that raise a Python exception.
target_compile_definitions(usermod_krux_secp256k1 INTERFACE
    ENABLE_MODULE_RECOVERY=1
    ENABLE_MODULE_EXTRAKEYS=1
    ENABLE_MODULE_SCHNORRSIG=1
    ECMULT_WINDOW_SIZE=4
    COMB_BLOCKS=2
    COMB_TEETH=5
    USE_EXTERNAL_DEFAULT_CALLBACKS
)

target_link_libraries(usermod INTERFACE usermod_krux_secp256k1)
