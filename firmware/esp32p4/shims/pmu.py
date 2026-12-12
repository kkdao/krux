# Stands in for MaixPy's pmu on the Waveshare 3.5, whose power chip is an
# AXP2101 on the bus the touch chip uses. The registers are those of the
# chip's data sheet, as XPowersLib and kiss-signer read them.
import time

_ADDRESS = 0x34
_STATUS_1 = 0x00  # bit 5: USB power, bit 3: a battery is connected
_STATUS_2 = 0x01  # bits 7 to 5: 1 while it charges
_CONFIG = 0x10  # bit 0: turn the power off
_CHIP_ID = 0x03
_PERCENT = 0xA4


class PMUController:
    """The battery and the power switch"""

    def __init__(self, i2c):
        self._i2c = i2c
        self._last = {}
        if i2c is None or self._read(_CHIP_ID) != 0x4A:
            raise OSError("no AXP2101")

    def _read(self, register):
        """A register. The value read before when the chip does not answer,
        so a busy bus never stops a page from being drawn."""
        try:
            self._last[register] = self._i2c.readfrom_mem(_ADDRESS, register, 1)[0]
        except OSError:
            pass
        return self._last.get(register, 0)

    def enable_adcs(self, _on):
        """The chip's own battery gauge runs from power up"""

    def battery_present(self):
        """True with a battery connected"""
        return bool(self._read(_STATUS_1) & 0x08)

    def battery_percent(self):
        """How full the battery is, by the chip's gauge"""
        return min(self._read(_PERCENT), 100)

    def usb_connected(self):
        """True with USB power"""
        return bool(self._read(_STATUS_1) & 0x20)

    def charging(self):
        """True while the battery charges"""
        return self._read(_STATUS_2) >> 5 == 1

    def enter_sleep_mode(self):
        """Turns the board off. Without a battery this returns, and Krux
        restarts the board, which is what its menu then offers."""
        if not self.battery_present():
            return
        try:
            config = self._i2c.readfrom_mem(_ADDRESS, _CONFIG, 1)[0]
            self._i2c.writeto_mem(_ADDRESS, _CONFIG, config | 0x01)
        except OSError:
            return
        # the power goes within this time
        time.sleep_ms(2000)
