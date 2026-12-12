# Krux's sensor module for the ESP32-P4 boards, with the camera code it
# calls.
add_library(usermod_krux_sensor INTERFACE)

get_filename_component(KRUX_CAMERA_SRC
    ${CMAKE_CURRENT_LIST_DIR}/../../../components/krux_camera ABSOLUTE)

target_sources(usermod_krux_sensor INTERFACE
    ${CMAKE_CURRENT_LIST_DIR}/sensor.c
    ${KRUX_CAMERA_SRC}/krux_camera.c
)

target_include_directories(usermod_krux_sensor INTERFACE
    ${KRUX_CAMERA_SRC}
)

target_link_libraries(usermod INTERFACE usermod_krux_sensor)
