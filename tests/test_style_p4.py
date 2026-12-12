import pytest

WIDTH, HEIGHT = 320, 480
BACK = (20, 50)
GO = (160, 440)
MIDDLE = (160, 240)
ADDRESS = "bc1q cr8t e4kr 609g cawu tmrz a0j4 xv80 jy8z 306f yu"


@pytest.fixture
def look(mocker, p4_ws35):
    """The P4 look over a screen that keeps what is written to it, and a
    glass that is touched at the points given, None for no finger"""
    import sys
    from krux import style_p4

    sys.modules["lcd"].string_has_wide_glyph.side_effect = lambda text: any(
        ord(char) >= 0x3000 for char in text
    )
    mocker.patch.object(style_p4.time, "sleep_ms", create=True)
    return style_p4


def touched(mocker, points):
    ctx = mocker.MagicMock()
    ctx.display.width.return_value = WIDTH
    ctx.display.height.return_value = HEIGHT
    ctx.input.touch.touch_driver.current_point.side_effect = points
    return ctx


def written():
    """The texts drawn in the new look, in order"""
    import sys

    return [call.args[2] for call in sys.modules["lcd"].text.call_args_list]


def test_wheel_go_keeps_the_middle_one(mocker, look):
    ctx = touched(mocker, [None, GO, None])
    assert look.pick(ctx, "Title", ["a", "b", "c"], 1) == 1


def test_wheel_back_picks_nothing(mocker, look):
    ctx = touched(mocker, [None, BACK, None])
    assert look.pick(ctx, "Title", ["a", "b", "c"], 1) is None


def test_wheel_follows_the_finger(mocker, look):
    names = [str(i) for i in range(9)]
    up = [(160, 300 - 10 * i) for i in range(9)]
    ctx = touched(mocker, [None] + up + [None, GO, None])
    # 80 pixels up are two steps of 36
    assert look.pick(ctx, "Title", names, 1) == 3


@pytest.mark.parametrize("start, end, last", [(0, 400, 0), (2, -400, 2)])
def test_wheel_stops_at_its_ends(mocker, look, start, end, last):
    drag = [(160, 240), (160, 240 + end)]
    ctx = touched(mocker, [None] + drag + [None, GO, None])
    assert look.pick(ctx, "Title", ["a", "b", "c"], start) == last


def test_wheel_drag_that_ends_on_go_is_not_a_tap(mocker, look):
    drag = [MIDDLE, (160, 360), GO]
    ctx = touched(mocker, [None] + drag + [None, BACK, None])
    assert look.pick(ctx, "Title", ["a", "b", "c"], 1) is None


def test_wheel_tap_brings_a_name_to_the_middle(mocker, look):
    below = (160, 310)
    ctx = touched(mocker, [None, below, None, GO, None])
    assert look.pick(ctx, "Title", ["a", "b", "c"], 1) == 2


def test_wheel_waits_for_the_finger_that_opened_it(mocker, look):
    ctx = touched(mocker, [GO, GO, None, BACK, None])
    assert look.pick(ctx, "Title", ["a", "b", "c"], 1) is None


@pytest.mark.parametrize("picked, stored", [(1, "test"), (None, "main"), (0, "main")])
def test_setting_is_stored_only_when_picked(mocker, look, picked, stored):
    from krux.krux_settings import Settings, DefaultWallet
    from krux.pages.settings_page import SettingsPage

    pick = mocker.patch.object(look, "pick", return_value=picked)
    setting = DefaultWallet.network
    namespace = Settings().wallet
    setting.__set__(namespace, "main")
    SettingsPage(mocker.MagicMock()).category_setting(namespace, setting)
    assert pick.call_args.args[2] == ["Mainnet", "Testnet"]
    assert setting.__get__(namespace) == stored


def test_languages_without_letters_are_not_offered(look):
    from krux.krux_settings import I18nSettings

    offered = look.choices(I18nSettings.locale)
    assert "en-US" in offered
    assert not {"ja-JP", "ko-KR", "zh-CN"} & set(offered)


@pytest.mark.parametrize(
    "text, mark",
    [
        ("Processing…", ""),
        ("Failed to load", ""),
        ("Warning:\n\nSigning raw hash. Proceed only if you trust it.", ":"),
    ],
)
def test_messages_take_the_new_look(look, text, mark):
    import sys
    from krux.display import Display

    Display().draw_centered_text(text, highlight_prefix=mark)
    assert written()
    sys.modules["lcd"].draw_string.assert_not_called()


@pytest.mark.parametrize(
    "text, mark",
    [
        # what is compared on the screen before signing
        ("Spend (1):\n\n" + ADDRESS + "\n\n₿ 0.00 100 000", ":"),
        (ADDRESS, ""),
        (ADDRESS.replace(" ", ""), ""),
        ("₿", ""),
        ("↳ abcdefff: loaded!", ":"),
        ("SHA256:\n\n" + "abcdef" * 10, ":"),
        ("AbcdefGhijklMnopqrStuvwx=", ""),
        # what a user typed, shown after a question
        ("Use current value? IlIl", "?"),
        # lines a page measured itself
        (["Processing"], ""),
    ],
)
def test_data_keeps_the_font_and_place_krux_gives_it(look, text, mark):
    import sys
    from krux.display import Display

    Display().draw_centered_text(text, highlight_prefix=mark)
    assert not written()
    sys.modules["lcd"].draw_string.assert_called()


def test_a_long_message_stays_on_the_screen(look):
    import sys
    from krux.display import Display

    text = "Fully erase your card in another device. " * 8
    Display().draw_centered_text(text)
    assert " ".join(written()).split() == text.split()
    for call in sys.modules["lcd"].text.call_args_list:
        assert 0 <= call.args[0] and 12 <= call.args[1] <= HEIGHT - 12


def test_test_networks_stand_out_in_the_wallet_box(mocker, look):
    import sys

    ctx = touched(mocker, [])
    for network, color in (("Mainnet", look.TEXT), ("Testnet", look.PILL_TEXT)):
        look.draw_wallet_box(ctx, network + "\nSingle-sig\n↳ m/84h/1h/0h", "73c5da0a")
        inks = {c.args[2]: c.args[3] for c in sys.modules["lcd"].text.call_args_list}
        assert inks[network] == color
        assert "m/84h/1h/0h" in inks


def test_touch_answers_by_rectangle(mocker, p4_ws35):
    from krux.touch import Touch

    touch = Touch(WIDTH, HEIGHT, 50)
    touch.set_rects([(0, 0, 100, 50), None, (0, 100, 100, 150)])
    assert touch._touched_index((50, 120)) == 2
    assert touch.valid_position((50, 120))
    # the space between two buttons belongs to neither
    assert not touch.valid_position((50, 75))
    touch.clear_regions()
    assert touch.valid_position((50, 75))


def test_empty_menu_keeps_its_way_back(mocker, look):
    """Nothing stored: only the heading and the arrow, whatever is swiped"""
    from krux.input import (
        BUTTON_TOUCH,
        SWIPE_DOWN,
        SWIPE_LEFT,
        SWIPE_RIGHT,
        SWIPE_UP,
    )
    from krux.pages import Menu, MENU_EXIT

    ctx = touched(mocker, [])
    ctx.wallet = None
    ctx.is_logged_in.return_value = False
    ctx.power_manager = None
    ctx.input.wait_for_fastnav_button.side_effect = [
        SWIPE_RIGHT,
        SWIPE_DOWN,
        SWIPE_LEFT,
        SWIPE_UP,
        BUTTON_TOUCH,
    ]
    ctx.input.touch.current_index.return_value = 0
    menu = Menu(ctx, [], title="From Storage")
    assert menu.run_loop() == (menu.back_index, MENU_EXIT)
    places = [call.args[0] for call in ctx.input.touch.set_rects.call_args_list]
    assert len(places) == 5
    for rects in places:
        ((left, top, right, bottom),) = rects
        assert left <= BACK[0] < right and top <= BACK[1] < bottom
    assert written().count("From Storage") == 5


def long_list(mocker, points, count=20):
    """A menu with more rows than the screen holds, and what was opened"""
    from krux.pages import Menu, MENU_CONTINUE

    ctx = touched(mocker, points)
    ctx.wallet = None
    ctx.is_logged_in.return_value = False
    ctx.power_manager = None
    ctx.input.touch.current_index.side_effect = lambda: ctx.input.touch.index
    opened = []

    def opens(name):
        def entry():
            opened.append(name)
            return MENU_CONTINUE

        return entry

    items = [("file%d" % i, opens(i)) for i in range(count)]
    return Menu(ctx, items, title="Files"), opened


FIRST = (160, 100)
LAST = (160, 455)


def test_a_long_list_is_one_page(mocker, look):
    from krux.pages import MENU_EXIT

    points = [None, FIRST, None, None, LAST, None, None, BACK, None]
    menu, opened = long_list(mocker, points)
    assert menu.run_loop() == (menu.back_index, MENU_EXIT)
    assert opened == [0, 7]
    assert not [text for text in written() if " / " in text]


def test_a_long_list_follows_the_finger_to_its_end(mocker, look):
    from krux.pages import MENU_EXIT

    # far past the end, held still there, then the last row and the way back
    drag = [(160, 450), (160, 430), (160, -900)] + [(160, -900)] * 12
    menu, opened = long_list(
        mocker, [None] + drag + [None, LAST, None, None, BACK, None]
    )
    assert menu.run_loop() == (menu.back_index, MENU_EXIT)
    assert opened == [19]
    # what was scrolled to is still there after the entry was opened
    assert menu.look.scrolled == 20 * look.ROW - (HEIGHT - look.MARGIN - 78)


def test_a_list_let_go_runs_on_and_a_touch_stops_it(mocker, look):
    from krux.pages import MENU_EXIT

    drag = [(160, 400 - 20 * i) for i in range(6)]
    points = [None] + drag + [None] * 5 + [FIRST, None, BACK, None]
    menu, opened = long_list(mocker, points)
    assert menu.run_loop() == (menu.back_index, MENU_EXIT)
    assert menu.look.scrolled > 100
    assert not opened


def test_a_long_list_is_shown_also_when_drawing_fails(mocker, look):
    import sys

    menu, _ = long_list(mocker, [])
    lcd = sys.modules["lcd"]
    lcd.box.side_effect = ValueError
    with pytest.raises(ValueError):
        menu.look._draw_list()
    lcd.window.assert_called_with()
    lcd.show.assert_called_once()


def test_a_long_list_lets_the_screensaver_start(mocker, look):
    menu, _ = long_list(mocker, None)
    menu.ctx.input.touch.touch_driver.current_point.side_effect = None
    menu.ctx.input.touch.touch_driver.current_point.return_value = None
    mocker.patch.object(
        look.time, "ticks_ms", side_effect=range(0, 10000, 100), create=True
    )
    assert menu.look.wait(False, 1000) is None


@pytest.mark.parametrize("rows, scrolls", [(8, False), (9, True)])
def test_only_a_list_too_long_for_the_screen_scrolls(mocker, look, rows, scrolls):
    menu, _ = long_list(mocker, [], rows)
    assert menu.look.scrolls == scrolls


def test_hidden_files_of_a_mac_are_not_listed(mocker, look):
    from krux.pages.file_manager import FileManager

    names = ["big.psbt", "._big.psbt", ".Spotlight-V100"]
    mocker.patch("os.listdir", return_value=names)
    mocker.patch("krux.sd_card.SDHandler.dir_exists", return_value=True)
    mocker.patch("krux.sd_card.SDHandler.file_exists", return_value=True)
    listed = mocker.patch("krux.pages.file_manager.Menu")
    listed.return_value.back_index = 1
    listed.return_value.run_loop.return_value = (1, None)
    ctx = touched(mocker, [])
    ctx.display.ascii_chars_per_line.return_value = 25
    FileManager(ctx).select_file(file_extension=".psbt")
    assert [item[0] for item in listed.call_args.args[1]] == ["big.psbt"]
