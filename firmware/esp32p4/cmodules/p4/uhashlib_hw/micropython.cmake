# SHA-256 and PBKDF2 on the P4's own hash engine.
add_library(usermod_krux_uhashlib_hw INTERFACE)

target_sources(usermod_krux_uhashlib_hw INTERFACE
    ${CMAKE_CURRENT_LIST_DIR}/uhashlib_hw.c
    ${CMAKE_CURRENT_LIST_DIR}/pbkdf2_engine.c
)

target_include_directories(usermod_krux_uhashlib_hw INTERFACE
    ${CMAKE_CURRENT_LIST_DIR}
)

target_link_libraries(usermod INTERFACE usermod_krux_uhashlib_hw)
