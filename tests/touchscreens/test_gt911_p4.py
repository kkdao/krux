import pytest


class Chip:
    """The touch chip's side of the I2C bus"""

    def __init__(self, addr=0x5D):
        self.addr = addr
        self.status = 0
        self.point = (0, 0)
        self.fail = False

    def readfrom_mem(self, addr, reg, count, mem_size):
        assert mem_size == 16
        if addr != self.addr or self.fail:
            raise OSError(5)
        if reg == 0x814E:
            return bytes([self.status])
        assert (reg, count) == (0x8150, 4)
        x, y = self.point
        return bytes([x & 0xFF, x >> 8, y & 0xFF, y >> 8])

    def writeto_mem(self, addr, reg, value, mem_size):
        assert (reg, value, mem_size) == (0x814E, 0, 16)
        if addr != self.addr or self.fail:
            raise OSError(5)
        self.status = 0

    def report(self, *point):
        self.status = 0x81 if point else 0x80
        if point:
            self.point = point


@pytest.fixture
def chip(mocker, p4_guition43):
    from krux.touchscreens import gt911_p4

    chip = Chip()
    mocker.patch.object(gt911_p4, "i2c_bus", chip)
    gt911_p4.touch_control.activate()
    return chip


def test_a_press_comes_once_and_in_layout_units(chip):
    from krux.touchscreens.gt911_p4 import touch_control

    assert not touch_control.event()
    assert touch_control.current_point() is None
    chip.report(479, 799)
    assert touch_control.event()
    assert touch_control.irq_point == (319, 532)
    # no new report: the finger is still there, and it is not a new press
    assert touch_control.current_point() == (319, 532)
    assert not touch_control.event()


def test_a_finger_that_moves_is_one_press(chip):
    from krux.touchscreens.gt911_p4 import touch_control

    chip.report(30, 300)
    assert touch_control.event()
    chip.report(300, 300)
    assert touch_control.current_point() == (200, 200)
    assert not touch_control.event()
    assert touch_control.irq_point == (20, 200)
    chip.report()
    assert touch_control.current_point() is None
    chip.report(300, 300)
    assert touch_control.event()


def test_finds_the_other_address(mocker, p4_guition43):
    from krux.touchscreens import gt911_p4

    mocker.patch.object(gt911_p4, "i2c_bus", Chip(0x14))
    gt911_p4.touch_control.activate()
    assert gt911_p4.touch_control.addr == 0x14


def test_no_chip_is_no_touch(mocker, p4_guition43):
    from krux.touchscreens import gt911_p4

    mocker.patch.object(gt911_p4, "i2c_bus", Chip(0x33))
    gt911_p4.touch_control.activate()
    assert gt911_p4.touch_control.addr is None
    assert gt911_p4.touch_control.current_point() is None
    assert not gt911_p4.touch_control.event()


def test_a_failed_read_keeps_the_last_state(chip):
    from krux.touchscreens.gt911_p4 import touch_control

    chip.report(30, 300)
    assert touch_control.event()
    chip.fail = True
    assert touch_control.current_point() == (20, 200)
    chip.fail = False
    chip.report()
    assert touch_control.current_point() is None


def test_krux_uses_it_and_hides_its_threshold(chip):
    from krux.krux_settings import Settings
    from krux.touch import Touch
    from krux.touchscreens.gt911_p4 import touch_control

    touch = Touch(534, 320, None, None)
    assert touch.touch_driver is touch_control
    assert not hasattr(Settings().hardware, "touch")


def test_the_3_5_keeps_its_threshold(p4_ws35):
    from krux.krux_settings import Settings

    assert Settings().hardware.touch.threshold == 22


def test_a_touch_from_before_the_start_is_forgotten(mocker, p4_guition43):
    from krux.touchscreens import gt911_p4

    chip = Chip()
    chip.report(240, 700)
    mocker.patch.object(gt911_p4, "i2c_bus", chip)
    gt911_p4.touch_control.activate()
    assert gt911_p4.touch_control.current_point() is None
    assert not gt911_p4.touch_control.event()


def test_a_finger_on_the_glass_at_start_keeps_touch(mocker, p4_guition43):
    from krux.touchscreens import gt911_p4

    chip = Chip()
    mocker.patch.object(gt911_p4, "i2c_bus", chip)
    mocker.patch("krux.touch.Touch.value", return_value=0)
    from krux.input import Input
    from krux.kboard import kboard

    assert Input().touch is not None
    assert kboard.has_touchscreen
