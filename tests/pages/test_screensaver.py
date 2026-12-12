import pytest

from tests.pages import create_ctx


def test_screensaver_m5stickv(m5stickv, mocker):
    """Test whether the screensaver is animating and changing color over time"""
    from krux.themes import theme
    from krux.input import BUTTON_ENTER, QR_ANIM_PERIOD
    from krux.display import SPLASH
    from krux.pages.screensaver import ScreenSaver
    import time

    SCREENSAVER_ANIMATION_TIME = QR_ANIM_PERIOD

    # a sequence of events to simulate users waiting and after some time press BUTTON_ENTER
    btn_seq = []
    time_seq = []
    tmp = SCREENSAVER_ANIMATION_TIME + 1
    for _ in range(28):
        time_seq.append(tmp)
        time_seq.append(tmp)
        tmp += SCREENSAVER_ANIMATION_TIME + 1
        btn_seq.append(None)

    time_seq.append(tmp)
    time_seq.append(tmp)
    btn_seq.append(BUTTON_ENTER)

    ctx = create_ctx(mocker, btn_seq)
    time.ticks_ms = mocker.MagicMock(side_effect=time_seq)

    screen_saver = ScreenSaver(ctx)
    screen_saver.start()

    ctx.display.draw_hcentered_text.assert_any_call(
        SPLASH[10], 182, theme.fg_color, theme.bg_color
    )
    ctx.display.draw_hcentered_text.assert_any_call(
        SPLASH[5], 112, theme.bg_color, theme.fg_color
    )
    ctx.input.wait_for_button.assert_called()
    assert ctx.input.wait_for_button.call_count == len(btn_seq)


@pytest.mark.parametrize(
    "name", ["Dark", "Light", "Orange", "CypherPunk", "CypherPink"]
)
def test_screensaver_p4_rains_in_the_colours_of_the_theme(mocker, p4_ws35, name):
    """The P4 boards leave the drawing to lcd.rain(), a frame each time no
    button or touch came, and stop at the first one"""
    import sys
    from krux import style_p4
    from krux.input import BUTTON_TOUCH
    from krux.pages.screensaver import ScreenSaver, RAIN_PERIOD

    style_p4.use_theme(name)
    lcd = sys.modules["lcd"]
    lcd.rain.reset_mock()
    ctx = mocker.MagicMock()
    ctx.input.wait_for_button.side_effect = [None, None, BUTTON_TOUCH]
    ScreenSaver(ctx).start()

    start = mocker.call(style_p4.BG, style_p4.ACCENT, style_p4.TEXT)
    assert lcd.rain.call_args_list == [start, mocker.call(), mocker.call()]
    # never blocks, so the watchdog is fed between frames
    assert (
        ctx.input.wait_for_button.call_args_list
        == [mocker.call(False, RAIN_PERIOD)] * 3
    )
    ctx.display.fill_rectangle.assert_not_called()


@pytest.mark.parametrize("board", ["m5stickv", "amigo", "dock", "cube", "wonder_mv"])
def test_screensaver_of_other_boards_is_the_splash(mocker, request, board):
    """Every other board draws the splash a line at a time, then the same
    with its two colours swapped"""
    request.getfixturevalue(board)
    import sys
    from krux.display import FONT_HEIGHT, SPLASH, TOTAL_LINES
    from krux.input import BUTTON_ENTER
    from krux.pages.screensaver import ScreenSaver
    from krux.themes import theme

    lcd = sys.modules["lcd"]
    lcd.rain.reset_mock()
    offset = (TOTAL_LINES - len(SPLASH)) // 2
    frames = len(SPLASH) + 2 * offset + 1
    ctx = mocker.MagicMock()
    ctx.display.width.return_value = 135
    ctx.input.wait_for_button.side_effect = [None] * (2 * frames - 1) + [BUTTON_ENTER]
    ScreenSaver(ctx).start()

    fills, texts = [], []
    fg, bg = theme.fg_color, theme.bg_color
    for ink, ground in ((fg, bg), (bg, fg)):
        fills += [
            mocker.call(0, i * FONT_HEIGHT, 135, FONT_HEIGHT, ground)
            for i in range(frames)
        ]
        texts += [
            mocker.call(line, (i + offset) * FONT_HEIGHT, ink, ground)
            for i, line in enumerate(SPLASH)
        ]
    assert ctx.display.fill_rectangle.call_args_list == fills
    assert ctx.display.draw_hcentered_text.call_args_list == texts
    ctx.display.clear.assert_called_once_with()
    assert set(map(str, ctx.input.wait_for_button.call_args_list)) == {
        "call(block=False)"
    }
    lcd.rain.assert_not_called()
