# AES for Krux's encryption, on the P4's own AES engine.
add_library(usermod_krux_ucryptolib INTERFACE)

target_sources(usermod_krux_ucryptolib INTERFACE
    ${CMAKE_CURRENT_LIST_DIR}/ucryptolib.c
)

target_link_libraries(usermod INTERFACE usermod_krux_ucryptolib)
