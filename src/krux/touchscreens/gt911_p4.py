# The MIT License (MIT)

# Copyright (c) 2021-2024 Krux contributors

# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:

# The above copyright notice and this permission notice shall be included in
# all copies or substantial portions of the Software.

# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN
# THE SOFTWARE.
# pylint: disable=W0231

# The GT911 on the ESP32-P4 boards, where it has no interrupt line. It is
# asked for its state each time Krux looks.

import board
from krux.touchscreens import Touchscreen
from krux.i2c import i2c_bus

# Which address it has depends on how the board pulls its interrupt pin
GT911_ADDRESSES = (0x5D, 0x14)
# Bit 7: there is a report nobody has taken yet. Bits 0 to 3: how many
# fingers it has.
GT911_STATUS = 0x814E
GT911_POINT_1 = 0x8150


class GT911P4(Touchscreen):
    """GT911 without an interrupt line"""

    def __init__(self):
        self.addr = None
        self.event_flag = False
        self.irq_point = None
        self._point = None
        # The panel's pixels, and the 320 wide screen Krux draws on
        self._panel_width = board.config["krux"]["display"]["panel_width"]
        self._width = board.config["lcd"]["height"]

    def activate(self, *_):
        """Finds the chip's address. A report from before the board started,
        such as the touch on Reboot, is thrown away: the chip keeps it and
        does not lose it with the restart."""
        for addr in GT911_ADDRESSES:
            try:
                i2c_bus.writeto_mem(addr, GT911_STATUS, 0, mem_size=16)
                self.addr = addr
                return
            except OSError:
                pass
        print("GT911 not found")

    def _poll(self):
        """Takes the chip's report, if there is a new one. The last one
        stands until then, as the chip also reports when a finger lifts. A
        report is only marked as taken after it was read, or a lift could
        be lost."""
        if self.addr is None:
            return
        try:
            status = i2c_bus.readfrom_mem(self.addr, GT911_STATUS, 1, mem_size=16)[0]
            if not status & 0x80:
                return
            point = None
            if status & 0x0F:
                data = i2c_bus.readfrom_mem(self.addr, GT911_POINT_1, 4, mem_size=16)
                point = (
                    (data[0] | data[1] << 8) * self._width // self._panel_width,
                    (data[2] | data[3] << 8) * self._width // self._panel_width,
                )
            i2c_bus.writeto_mem(self.addr, GT911_STATUS, 0, mem_size=16)
        except OSError as e:
            print("GT911 read error:", e)
            return
        if point and not self._point:
            self.event_flag = True
            self.irq_point = point
        self._point = point

    def current_point(self):
        """If touch is pressed, returns x and y points"""
        self._poll()
        return self._point

    def event(self):
        """Returns event status and clears its flag"""
        self._poll()
        flag = self.event_flag
        self.event_flag = False
        return flag


touch_control = GT911P4()
