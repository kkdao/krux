# Stands in for MaixPy's fpioa_manager on the ESP32-P4 boards.
#
# On a K210 any function can be put on any pin, and Krux does that with
# fm.register(pin, fm.fpioa.GPIOHS1) before it makes GPIO(GPIO.GPIOHS1).
# Here a pin is a pin, so register() only remembers which pin a function
# name was given, for Maix.GPIO to look up.


class _Functions:
    """fm.fpioa.ANY_NAME is the name itself"""

    def __getattr__(self, name):
        return name


class _Manager:
    def __init__(self):
        self.fpioa = _Functions()
        self._pins = {}

    def register(self, pin, function, force=False):
        """Remembers the pin a function was put on"""
        self._pins[function] = pin

    def unregister(self, pin):
        """Forgets every function put on the pin"""
        for function in [f for f, p in self._pins.items() if p == pin]:
            del self._pins[function]

    def pin_of(self, function):
        """The pin a function was put on"""
        return self._pins[function]


fm = _Manager()
