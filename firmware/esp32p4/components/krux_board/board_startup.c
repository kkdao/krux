// MicroPython's start up hook for the Krux boards. Runs before the Python
// task exists, so the radio chip is in reset before any Python runs.
#include "krux_board.h"

void boardctrl_startup(void);

void krux_board_startup(void) {
    boardctrl_startup();
    krux_board_radio_hold();
}
