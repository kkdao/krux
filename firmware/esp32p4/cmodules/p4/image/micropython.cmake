# Krux's image module for the ESP32-P4 boards. The QR decoder and the
# colour table are the files MaixPy builds for the K210 boards.
add_library(usermod_krux_image INTERFACE)

target_sources(usermod_krux_image INTERFACE
    ${CMAKE_CURRENT_LIST_DIR}/image.c
    ${KRUX_MAIXPY_SRC}/omv/img/lab_tab.c
    ${KRUX_MAIXPY_SRC}/k_quirc/src/k_quirc.c
    ${KRUX_MAIXPY_SRC}/k_quirc/src/k_quirc_decode.c
    ${KRUX_MAIXPY_SRC}/k_quirc/src/k_quirc_identify.c
    ${KRUX_MAIXPY_SRC}/k_quirc/src/k_quirc_version.c
)

target_include_directories(usermod_krux_image INTERFACE
    ${CMAKE_CURRENT_LIST_DIR}
    ${KRUX_MAIXPY_SRC}/k_quirc/include
)

# The first two as in MaixPy's build. The third makes find_inverted work:
# a frame with no code in it is searched once more as its negative.
target_compile_definitions(usermod_krux_image INTERFACE
    K_QUIRC_ADAPTIVE_THRESHOLD
    K_QUIRC_BILINEAR_THRESHOLD
    K_QUIRC_INVERTED_RETRY
)

target_link_libraries(usermod INTERFACE usermod_krux_image)
