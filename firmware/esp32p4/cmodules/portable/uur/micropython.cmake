# Krux's uUR module, straight from the bc-ur submodule inside MaixPy. Its
# binding builds on both MicroPythons, so nothing is rewritten. SHA-256 is
# the library's own bundled one.
add_library(usermod_krux_uur INTERFACE)

set(KRUX_BCUR ${KRUX_MAIXPY_SRC}/bc-ur)

file(GLOB KRUX_BCUR_SOURCES
    ${KRUX_BCUR}/src/*.c
    ${KRUX_BCUR}/src/types/*.c
)

target_sources(usermod_krux_uur INTERFACE
    ${KRUX_BCUR}/uUR.c
    ${KRUX_BCUR_SOURCES}
    ${KRUX_BCUR}/src/sha256/sha256.c
)

target_include_directories(usermod_krux_uur INTERFACE
    ${KRUX_BCUR}
    ${KRUX_BCUR}/src
    ${KRUX_BCUR}/src/types
)

target_link_libraries(usermod INTERFACE usermod_krux_uur)
