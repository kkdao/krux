# Stands in for MaixPy's Maix module on the ESP32-P4 boards. Krux uses one
# thing from it, GPIO, for the touch chip's interrupt line, buttons and the
# light. It is machine.Pin underneath.
from machine import Pin

from fpioa_manager import fm


class GPIO:
    """A pin, made the way Krux makes one on MaixPy"""

    IN = 0
    OUT = 1
    PULL_NONE = 0
    PULL_UP = 1
    PULL_DOWN = 2
    IRQ_RISING = 1
    IRQ_FALLING = 2
    IRQ_BOTH = 3

    def __init__(self, function, mode=0, pull=0):
        self._pin = Pin(
            fm.pin_of(function),
            Pin.OUT if mode == GPIO.OUT else Pin.IN,
            {GPIO.PULL_UP: Pin.PULL_UP, GPIO.PULL_DOWN: Pin.PULL_DOWN}.get(pull),
        )

    def value(self, level=None):
        """Reads the pin, or sets it"""
        if level is None:
            return self._pin.value()
        self._pin.value(level)
        return None

    def irq(self, handler, trigger):
        """Calls handler(this GPIO) on the edge given, as MaixPy does"""
        edges = 0
        if trigger & GPIO.IRQ_RISING:
            edges |= Pin.IRQ_RISING
        if trigger & GPIO.IRQ_FALLING:
            edges |= Pin.IRQ_FALLING
        self._pin.irq(lambda _: handler(self), edges)

    def disirq(self):
        """Stops calling the handler"""
        self._pin.irq(None)


# MaixPy's names for the functions a pin can be given, the same values as
# fm.fpioa has for them
for _n in range(32):
    setattr(GPIO, "GPIOHS%d" % _n, "GPIOHS%d" % _n)
for _n in range(8):
    setattr(GPIO, "GPIO%d" % _n, "GPIO%d" % _n)
del _n
