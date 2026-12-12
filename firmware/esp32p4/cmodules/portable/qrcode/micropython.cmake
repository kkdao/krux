# Krux's qrcode module: the MaixPy binding, rewritten for current MicroPython
# by port_from_maixpy.py, over the qrcodegen copy in the MaixPy submodule.
add_library(usermod_krux_qrcode INTERFACE)

set(KRUX_QRCODEGEN ${KRUX_MAIXPY_SRC}/qrcode/qrcodegen)

target_sources(usermod_krux_qrcode INTERFACE
    ${CMAKE_CURRENT_LIST_DIR}/qrcode.c
    ${KRUX_QRCODEGEN}/qrcodegen.c
)

target_include_directories(usermod_krux_qrcode INTERFACE
    ${KRUX_QRCODEGEN}
)

target_link_libraries(usermod INTERFACE usermod_krux_qrcode)
