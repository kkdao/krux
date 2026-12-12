import pytest

WIDTH, HEIGHT = 320, 480
BACK = (20, 50)
GO = (160, 440)
MIDDLE = (160, 240)


@pytest.fixture
def look(mocker, p4_ws35):
    """The wheel over a glass that does nothing"""
    from krux import wheel_p4

    mocker.patch.object(wheel_p4.time, "sleep_ms", create=True)
    return wheel_p4


def touched(mocker, points):
    ctx = mocker.MagicMock()
    ctx.display.width.return_value = WIDTH
    ctx.display.height.return_value = HEIGHT
    ctx.input.touch.touch_driver.current_point.side_effect = points
    return ctx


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
