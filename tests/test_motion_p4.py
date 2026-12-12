import pytest

from tests.test_style_p4 import (  # pylint: disable=unused-import
    BACK,
    FIRST,
    HEIGHT,
    WIDTH,
    long_list,
    look,
    touched,
)


@pytest.fixture
def motion_p4(look):
    from krux import motion_p4

    return motion_p4


def switch_motion(on):
    from krux.krux_settings import Settings

    Settings().appearance.animations = on


@pytest.mark.parametrize("on", [True, False])
def test_motion_can_be_switched_off(mocker, motion_p4, look, on):
    import sys

    lcd = sys.modules["lcd"]
    for name in ("fade", "light", "icon", "arc", "stroke", "hold"):
        getattr(lcd, name).reset_mock()
    switch_motion(on)
    ctx = touched(mocker, None)
    ctx.wallet.key.fingerprint_hex_str.return_value = "73c5da0a"
    motion_p4.fade()
    motion_p4.light(0, 0, 10, 10)
    motion_p4.reveal_fingerprint(ctx)
    motion_p4.draw_tick(ctx)
    for name in ("fade", "light", "icon", "arc", "stroke", "hold"):
        assert getattr(lcd, name).called == on
    assert ctx.display.clear.called == on
    switch_motion(True)


def test_the_fingerprint_stands_complete_at_the_end(mocker, motion_p4, look):
    import sys

    lcd = sys.modules["lcd"]
    ctx = touched(mocker, None)
    ctx.wallet.key.fingerprint_hex_str.return_value = "73c5da0a"
    lcd.draw_string.reset_mock()
    lcd.hold.reset_mock()
    lcd.show.reset_mock()
    motion_p4.reveal_fingerprint(ctx)
    drawn = [call.args[2:4] for call in lcd.draw_string.call_args_list]
    assert drawn[-1] == ("73c5da0a", look.HIGHLIGHT)
    # what has not settled is never in the colour of a fingerprint
    for text, ink in drawn:
        assert ink == look.OFF or "73c5da0a".startswith(text)
    # the whole icon is open by then
    assert lcd.icon.call_args.args[5] >= motion_p4.REVEAL_ICON * 0.71
    assert lcd.hold.call_count == lcd.show.call_count == motion_p4.REVEAL_FRAMES


def test_what_is_lit_is_what_was_touched(mocker, motion_p4, look):
    import sys
    from krux.touch import Touch

    lcd = sys.modules["lcd"]
    touch = Touch(WIDTH, HEIGHT, 1)

    def lit(index):
        lcd.light.reset_mock()
        motion_p4.light_touched(touch, index)
        return lcd.light.call_args and lcd.light.call_args.args[:4]

    # nothing to light where the whole screen answers
    assert lit(0) is None
    touch.set_rects([(0, 0, 100, 50), None], [(10, 10, 90, 40), None])
    assert lit(0) == (10, 10, 80, 30)
    assert lit(1) is None
    touch.set_rects([(0, 0, 100, 50)])
    assert lit(0) == (0, 0, 100, 50)
    # the cell of a keypad, less the edge its key leaves
    touch.set_regions([0, 100, 200], [100, 150, 200])
    assert lit(3) == (102, 152, 96, 46)
    assert lit(7) is None
    touch.clear_regions()
    assert lit(0) is None


def test_menus_fade_and_light_up(mocker, motion_p4, look):
    import sys
    from krux.pages import MENU_EXIT

    lcd = sys.modules["lcd"]
    lcd.fade.reset_mock()
    lcd.light.reset_mock()
    menu, _ = long_list(mocker, [None, FIRST, None, None, BACK, None])
    assert menu.run_loop() == (menu.back_index, MENU_EXIT)
    # the list, the entry, the list again and the way out
    assert lcd.fade.call_count == 4
    row, back = [call.args[:4] for call in lcd.light.call_args_list]
    assert row == (look.MARGIN, 78, WIDTH - 2 * look.MARGIN, look.ROW)
    assert back == (look.MARGIN, look.TOP_BAR + 6, look.HEAD, look.HEAD)
