# C modules for Krux on the ESP32-P4 boards, handed to MicroPython's build
# as USER_C_MODULES.
#
# The libraries come from the MaixPy submodule, at the commit the K210
# boards build, so both families of boards run the same crypto code.
get_filename_component(KRUX_MAIXPY_SRC
    ${CMAKE_CURRENT_LIST_DIR}/../../MaixPy/components/micropython/port/src ABSOLUTE)

include(${CMAKE_CURRENT_LIST_DIR}/portable/secp256k1/micropython.cmake)
include(${CMAKE_CURRENT_LIST_DIR}/portable/uhashlib/micropython.cmake)
include(${CMAKE_CURRENT_LIST_DIR}/portable/qrcode/micropython.cmake)
include(${CMAKE_CURRENT_LIST_DIR}/portable/uur/micropython.cmake)
include(${CMAKE_CURRENT_LIST_DIR}/portable/shannon/micropython.cmake)
include(${CMAKE_CURRENT_LIST_DIR}/portable/base32/micropython.cmake)
include(${CMAKE_CURRENT_LIST_DIR}/portable/base43/micropython.cmake)

# The screen and the camera, only when the board names itself.
if(KRUX_BOARD)
    include(${CMAKE_CURRENT_LIST_DIR}/p4/lcd/micropython.cmake)
    include(${CMAKE_CURRENT_LIST_DIR}/p4/sensor/micropython.cmake)
    include(${CMAKE_CURRENT_LIST_DIR}/p4/image/micropython.cmake)
    include(${CMAKE_CURRENT_LIST_DIR}/p4/p4hw/micropython.cmake)
    include(${CMAKE_CURRENT_LIST_DIR}/p4/ucryptolib/micropython.cmake)
    include(${CMAKE_CURRENT_LIST_DIR}/p4/uhashlib_hw/micropython.cmake)
endif()
