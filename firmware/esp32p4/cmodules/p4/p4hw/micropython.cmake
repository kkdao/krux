# The I2C bus and backlight of an ESP32-P4 board, for Krux's Python. The
# board file itself is compiled by the lcd module next door.
add_library(usermod_krux_p4hw INTERFACE)

target_sources(usermod_krux_p4hw INTERFACE
    ${CMAKE_CURRENT_LIST_DIR}/p4hw.c
)

target_include_directories(usermod_krux_p4hw INTERFACE
    ${CMAKE_CURRENT_LIST_DIR}/../../../components/krux_board
)

target_link_libraries(usermod INTERFACE usermod_krux_p4hw)
