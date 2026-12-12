# Krux's lcd module for the ESP32-P4 boards, with the board file it draws
# through. KRUX_BOARD, KRUX_BOARD_FILE and KRUX_WIDTH are set in the board's
# mpconfigboard.cmake.
add_library(usermod_krux_lcd INTERFACE)

get_filename_component(KRUX_BOARD_SRC
    ${CMAKE_CURRENT_LIST_DIR}/../../../components/krux_board ABSOLUTE)

# The fonts made by firmware/esp32p4/fonts/gen_fonts.sh for this screen's
# width, KRUX_WIDTH, compiled as they were written. LV_LVGL_H_INCLUDE_SIMPLE
# below is for them.
get_filename_component(KRUX_FONTS
    ${CMAKE_CURRENT_LIST_DIR}/../../../fonts/out ABSOLUTE)

target_sources(usermod_krux_lcd INTERFACE
    ${CMAKE_CURRENT_LIST_DIR}/lcd.c
    ${CMAKE_CURRENT_LIST_DIR}/motion.c
    ${CMAKE_CURRENT_LIST_DIR}/rain.c
    ${CMAKE_CURRENT_LIST_DIR}/gather.c
    ${KRUX_FONTS}/${KRUX_WIDTH}/krux_mono20.c
    ${KRUX_FONTS}/${KRUX_WIDTH}/krux_hero26.c
    ${KRUX_FONTS}/${KRUX_WIDTH}/krux_title16.c
    ${KRUX_FONTS}/${KRUX_WIDTH}/krux_big20.c
    ${KRUX_FONTS}/${KRUX_WIDTH}/krux_label14.c
    ${KRUX_FONTS}/${KRUX_WIDTH}/krux_sub12.c
    ${KRUX_FONTS}/${KRUX_WIDTH}/krux_small11.c
    ${KRUX_FONTS}/${KRUX_WIDTH}/krux_data13.c
    ${KRUX_FONTS}/krux_rain.c
    ${CMAKE_CURRENT_LIST_DIR}/../../../icons/out/krux_icons_${KRUX_WIDTH}.c
    ${CMAKE_CURRENT_LIST_DIR}/../../../icons/out/krux_shapes_${KRUX_WIDTH}.c
    ${KRUX_BOARD_SRC}/${KRUX_BOARD_FILE}
    ${KRUX_BOARD_SRC}/board_startup.c
)

target_include_directories(usermod_krux_lcd INTERFACE
    ${KRUX_BOARD_SRC}
    ${CMAKE_CURRENT_LIST_DIR}
    ${KRUX_FONTS}
    ${CMAKE_CURRENT_LIST_DIR}/../../../icons/out
)

target_compile_definitions(usermod_krux_lcd INTERFACE
    KRUX_BOARD_${KRUX_BOARD}=1
    LV_LVGL_H_INCLUDE_SIMPLE=1
)

# MicroPython's pass that collects module and string names preprocesses the
# same sources without a user module's own definitions, so it is told too.
list(APPEND MICROPY_CPP_DEF_EXTRA KRUX_BOARD_${KRUX_BOARD}=1 LV_LVGL_H_INCLUDE_SIMPLE=1)

# The 5 inch board's panel driver, which ESP-IDF's registry only has with an
# I2C driver of its own in it.
if(KRUX_BOARD STREQUAL "WS5")
    get_filename_component(KRUX_HX8394_SRC
        ${CMAKE_CURRENT_LIST_DIR}/../../../components/krux_hx8394 ABSOLUTE)
    target_sources(usermod_krux_lcd INTERFACE ${KRUX_HX8394_SRC}/esp_lcd_hx8394.c)
    target_include_directories(usermod_krux_lcd INTERFACE ${KRUX_HX8394_SRC})
endif()

target_link_libraries(usermod INTERFACE usermod_krux_lcd)
