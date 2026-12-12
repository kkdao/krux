# Krux's shannon module. The binding is the MaixPy one, rewritten for current
# MicroPython by port_from_maixpy.py.
add_library(usermod_krux_shannon INTERFACE)

target_sources(usermod_krux_shannon INTERFACE
    ${CMAKE_CURRENT_LIST_DIR}/shannon.c
)

target_link_libraries(usermod INTERFACE usermod_krux_shannon)
