# Krux's sensor module for the ESP32-P4 boards, with the camera code it
# calls.
add_library(usermod_krux_sensor INTERFACE)

get_filename_component(KRUX_CAMERA_SRC
    ${CMAKE_CURRENT_LIST_DIR}/../../../components/krux_camera ABSOLUTE)

target_sources(usermod_krux_sensor INTERFACE
    ${CMAKE_CURRENT_LIST_DIR}/sensor.c
    ${KRUX_CAMERA_SRC}/krux_camera.c
    ${KRUX_CAMERA_SRC}/krux_light.c
)

target_include_directories(usermod_krux_sensor INTERFACE
    ${KRUX_CAMERA_SRC}
)

# The Guition's OV02C10, which esp_cam_sensor has no driver for at this
# version. The definitions are the defaults of the driver's own Kconfig file.
# The sensor is found through a table its detect function puts itself in, so
# nothing calls it by name and the linker is told to keep it.
if(KRUX_BOARD STREQUAL "GUITION43")
    get_filename_component(KRUX_OV02C10_SRC
        ${CMAKE_CURRENT_LIST_DIR}/../../../components/krux_ov02c10 ABSOLUTE)
    target_sources(usermod_krux_sensor INTERFACE ${KRUX_OV02C10_SRC}/ov02c10.c)
    target_include_directories(usermod_krux_sensor INTERFACE ${KRUX_OV02C10_SRC})
    target_compile_definitions(usermod_krux_sensor INTERFACE
        CONFIG_CAMERA_OV02C10=1
        CONFIG_CAMERA_OV02C10_AUTO_DETECT_MIPI_INTERFACE_SENSOR=1
        CONFIG_CAMERA_OV02C10_MIPI_IF_FORMAT_INDEX_DAFAULT=0
        CONFIG_CAMERA_OV02C10_CSI_LINESYNC_ENABLE=1
        CONFIG_CAMERA_OV02C10_ISP_AF_ENABLE=1
        CONFIG_CAMERA_OV02C10_ABSOLUTE_GAIN_LIMIT=66016
        CONFIG_CAMERA_OV02C10_ANA_GAIN_PRIORITY=1
    )
    target_link_libraries(usermod_krux_sensor INTERFACE "-u ov02c10_detect")
endif()

target_link_libraries(usermod INTERFACE usermod_krux_sensor)
