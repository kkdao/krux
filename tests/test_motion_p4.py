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
    import sys
    from krux import motion_p4

    lcd = sys.modules["lcd"]
    lcd.gather_size = lambda name: {"fingerprint": 132, "signed": 88}[name]
    lcd.GATHER_WHOLE, lcd.GATHER_END = 390, 520
    return motion_p4


MAINNET = {"name": "Mainnet"}
TESTNET = {"name": "Testnet"}


def loaded(mocker, network=MAINNET):
    ctx = touched(mocker, None)
    ctx.wallet.key.fingerprint = b"\x73\xc5\xda\x0a"
    ctx.wallet.key.fingerprint_hex_str.return_value = "73c5da0a"
    ctx.wallet.key.network = network
    return ctx


def switch_motion(on):
    from krux.krux_settings import Settings

    Settings().appearance.animations = on


@pytest.mark.parametrize("on", [True, False])
def test_motion_can_be_switched_off(mocker, motion_p4, look, on):
    import sys

    lcd = sys.modules["lcd"]
    for name in ("fade", "light", "gather", "hold"):
        getattr(lcd, name).reset_mock()
    switch_motion(on)
    ctx = loaded(mocker)
    motion_p4.fade()
    motion_p4.light(0, 0, 10, 10)
    motion_p4.reveal_fingerprint(ctx)
    for name in ("fade", "light", "gather", "hold"):
        assert getattr(lcd, name).called == on
    assert ctx.display.clear.called == on
    switch_motion(True)


def test_the_fingerprint_stands_complete_at_the_end(mocker, motion_p4, look):
    import sys

    lcd = sys.modules["lcd"]
    ctx = loaded(mocker)
    lcd.draw_string.reset_mock()
    lcd.hold.reset_mock()
    lcd.show.reset_mock()
    motion_p4.reveal_fingerprint(ctx)
    drawn = [call.args[2:4] for call in lcd.draw_string.call_args_list]
    assert drawn[-1] == ("73c5da0a", look.HIGHLIGHT)
    # what has not settled is never in the colour of a fingerprint
    for text, ink in drawn:
        assert ink == look.OFF or "73c5da0a".startswith(text)
    # it is made of the bits of this fingerprint, and complete by then
    assert lcd.gather.call_args.args[2:5] == (
        "fingerprint",
        lcd.GATHER_END,
        b"\x73\xc5\xda\x0a",
    )
    assert lcd.hold.call_count == lcd.show.call_count


@pytest.mark.parametrize("on", [True, False])
def test_the_tick_is_complete_with_and_without_motion(mocker, motion_p4, look, on):
    import sys

    lcd = sys.modules["lcd"]
    lcd.hold.reset_mock()
    lcd.show.reset_mock()
    switch_motion(on)
    motion_p4.draw_tick(loaded(mocker), b"\x01\x02", 72, "Signed")
    switch_motion(True)
    shape, moment, number, _, ink = lcd.gather.call_args.args[2:7]
    assert (shape, moment, number) == ("signed", lcd.GATHER_END, b"\x01\x02")
    assert ink == look.SIGNED
    assert lcd.text.call_args.args[2:4] == ("Signed", look.TEXT)
    assert lcd.hold.call_count == lcd.show.call_count


def test_the_tick_takes_the_colour_of_a_theme_that_has_one(motion_p4, look):
    from krux.krux_settings import ThemeSettings

    for name, signed in (
        (ThemeSettings.DARK_THEME_NAME, "HIGHLIGHT"),
        (ThemeSettings.LIGHT_THEME_NAME, "HIGHLIGHT"),
        (ThemeSettings.ORANGE_THEME_NAME, "ACCENT"),
    ):
        look.use_theme(name)
        assert look.SIGNED == getattr(look, signed)
    look.use_theme(ThemeSettings.DARK_THEME_NAME)


def test_the_colours_between_two(motion_p4, look):
    assert motion_p4.mix(look.BG, look.HIGHLIGHT, 0, 5) == look.BG
    assert motion_p4.mix(look.BG, look.HIGHLIGHT, 5, 5) == look.HIGHLIGHT
    assert motion_p4.mix(look.grey(0), look.grey(20), 1, 2) == look.grey(10)


@pytest.mark.parametrize("network", [MAINNET, TESTNET])
def test_the_fingerprint_ends_where_the_top_bar_has_it(
    mocker, motion_p4, look, network
):
    import sys

    lcd = sys.modules["lcd"]
    ctx = loaded(mocker, network)
    draw = mocker.patch.object(look, "draw_fingerprint")
    lcd.keep.return_value = True
    lcd.place.reset_mock()
    motion_p4.reveal_fingerprint(ctx)
    at_the_end = draw.call_args
    look.draw_top_bar(ctx)
    assert draw.call_args == at_the_end

    # on the way there the number and the fingerprint never touch, and
    # neither is ever drawn larger than it was
    boxes = [call.args for call in lcd.place.call_args_list]
    assert len(boxes) == 2 * (motion_p4.GLIDE_FRAMES - 1)
    for icon, text in zip(boxes[::2], boxes[1::2]):
        x, y, width, height = icon[4:]
        assert x + width <= text[4] or y + height <= text[5]
        for box in (icon, text):
            assert 0 < box[6] <= box[2] and 0 < box[7] <= box[3]


def test_the_fingerprint_stays_when_the_screen_cannot_be_kept(mocker, motion_p4, look):
    import sys

    lcd = sys.modules["lcd"]
    lcd.keep.return_value = False
    lcd.place.reset_mock()
    motion_p4.reveal_fingerprint(loaded(mocker))
    lcd.place.assert_not_called()
    lcd.keep.return_value = True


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
