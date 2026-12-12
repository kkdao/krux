# Krux's base32 module. The binding is the MaixPy one, rewritten for current
# MicroPython by port_from_maixpy.py.
add_library(usermod_krux_base32 INTERFACE)

target_sources(usermod_krux_base32 INTERFACE
    ${CMAKE_CURRENT_LIST_DIR}/base32.c
)

target_link_libraries(usermod INTERFACE usermod_krux_base32)
