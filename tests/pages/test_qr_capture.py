from tests.pages import create_ctx
from tests.test_qr import tdata

from tests.shared_mocks import (
    snapshot_generator,
    SNAP_ANIMATED_QR,
    DONT_FIND_ANYTHING,
    SNAP_FIND_ANIMATED_SKIPPING,
    SNAP_REPEAT_QRCODE,
    TimeMocker,
    mock_context,
)


def test_capture_qr_code(mocker, multiple_devices, tdata):
    from krux.pages.qr_capture import QRCodeCapture
    from krux.qr import FORMAT_PMOFN, FORMAT_UR
    from uUR import UR, Types
    from krux.wdt import wdt

    cases = [
        [
            # tdata.TEST_PARTS_FORMAT_PMOFN contains tdata.TEST_DATA_B58,
            # split in a 3 parts PMofN QR code
            tdata.TEST_PARTS_FORMAT_PMOFN,
            tdata.TEST_DATA_B58,
        ],
        [
            # UR QR code
            tdata.TEST_PARTS_FORMAT_MULTIPART_UR,
            tdata.TEST_DATA_BYTES,
        ],
    ]
    time_mocker = TimeMocker(1000)
    mocker.patch("time.ticks_ms", time_mocker.tick)
    for case in cases:
        ctx = create_ctx(mocker, None)
        # Mocking the snapshot method to return an animated QR code
        mocker.patch.object(
            ctx.camera,
            "snapshot",
            new=snapshot_generator(
                outcome=SNAP_ANIMATED_QR,
                animated_qr=case[0],
            ),
        )
        spy_wdt = mocker.spy(wdt, "feed")
        spy_sensor_stop = mocker.spy(ctx.camera, "stop_sensor")
        qr_capturer = QRCodeCapture(ctx)

        qr_code, qr_format = qr_capturer.qr_capture_loop()
        if isinstance(qr_code, str):
            assert qr_code == case[1]
            assert qr_format == FORMAT_PMOFN
        elif isinstance(qr_code, UR):
            qr_data = Types.psbt_from_cbor(qr_code.cbor)
            assert qr_data == case[1]
            assert qr_format == FORMAT_UR

        ctx.display.to_landscape.assert_has_calls(
            [mocker.call() for _ in range(len(case[0]))]
        )
        ctx.display.to_portrait.assert_has_calls(
            [mocker.call() for _ in range(len(case[0]))]
        )
        ctx.display.draw_centered_text.assert_has_calls(
            [mocker.call("Loading Camera…")]
        )
        spy_sensor_stop.assert_called()
        spy_wdt.assert_called()


def test_camera_antiglare(mocker, m5stickv):
    from krux.pages.qr_capture import QRCodeCapture
    from krux.camera import (
        OV7740_ID,
        OV2640_ID,
        GC2145_ID,
        GC0328_ID,
        ANTI_GLARE_MODE,
        ZOOMED_MODE,
        QR_SCAN_MODE,
    )

    mode = QR_SCAN_MODE

    def toggle_camera_mode():
        nonlocal mode
        if mode == QR_SCAN_MODE:
            mode = ANTI_GLARE_MODE
        elif mode == ANTI_GLARE_MODE:
            mode = ZOOMED_MODE
        elif mode == ZOOMED_MODE:
            mode = QR_SCAN_MODE
        return mode

    time_mocker = TimeMocker(1001)
    ctx = mock_context(mocker)
    mocker.patch.object(
        ctx.camera,
        "snapshot",
        new=snapshot_generator(outcome=DONT_FIND_ANYTHING),
    )
    mocker.patch.object(
        ctx.camera,
        "toggle_camera_mode",
        side_effect=toggle_camera_mode,
    )
    cameras = [OV7740_ID, OV2640_ID, GC2145_ID, GC0328_ID]
    for cam_id in cameras:
        mocker.patch.object(ctx.camera.sensor, "get_id", lambda: cam_id)
        PAGE_SEQ = [False, True, False, True, False, True, False]
        PAGE_PREV_SEQ = [False, False, False, False, False, False, True]
        mocker.patch("time.ticks_ms", time_mocker.tick)
        ctx.input.page_event = mocker.MagicMock(side_effect=PAGE_SEQ)
        ctx.input.page_prev_event = mocker.MagicMock(side_effect=PAGE_PREV_SEQ)
        mocker.spy(ctx.camera, "toggle_camera_mode")
        qr_capturer = QRCodeCapture(ctx)
        qr_code, _ = qr_capturer.qr_capture_loop()
        assert qr_code == None
        ctx.camera.toggle_camera_mode.assert_has_calls([mocker.call()] * 2)
        assert ctx.camera.toggle_camera_mode.call_count == 3
        ctx.light.turn_on.call_count == 0
        ctx.display.draw_centered_text.assert_has_calls(
            [mocker.call("Anti-glare mode")]
        )
        ctx.display.draw_centered_text.assert_has_calls([mocker.call("Zoomed mode")])
        ctx.display.draw_centered_text.assert_has_calls([mocker.call("Standard mode")])


def test_light_control(mocker, multiple_devices):
    from krux.pages.qr_capture import QRCodeCapture

    time_mocker = TimeMocker(1001)

    ctx = create_ctx(mocker, None)
    mocker.patch.object(
        ctx.camera,
        "snapshot",
        new=snapshot_generator(outcome=DONT_FIND_ANYTHING),
    )
    mocker.patch("time.ticks_ms", time_mocker.tick)
    # Light goes on when the enter button is pressed (and value becomes 0-False)
    ENTER_SEQ = [
        True,
        False,
        True,
        True,
        True,
    ]
    ctx.input.enter_value = mocker.MagicMock(side_effect=ENTER_SEQ)
    # Leaves the loop at 5th iteration
    TOUCH_PREV_SEQ = [False, False, False, False, True]
    ctx.input.touch_event = mocker.MagicMock(side_effect=TOUCH_PREV_SEQ)
    qr_capturer = QRCodeCapture(ctx)
    qr_code, qr_format = qr_capturer.qr_capture_loop()
    assert qr_code == None
    if ctx.light:
        ctx.light.turn_on.assert_called_once()
        ctx.light.turn_off.assert_called()


def test_capture_qr_code_loop_returns_early_when_requested(mocker, m5stickv, tdata):
    from krux.pages.qr_capture import QRCodeCapture
    from krux.qr import FORMAT_PMOFN

    time_mocker = TimeMocker(1001)

    ctx = create_ctx(mocker, None)

    # Mocking the snapshot method to return an animated QR code
    mocker.patch.object(
        ctx.camera,
        "snapshot",
        new=snapshot_generator(
            outcome=SNAP_ANIMATED_QR,
            animated_qr=tdata.TEST_PARTS_FORMAT_PMOFN,
        ),
    )
    # Leaves the loop at 2nd iteration
    PAGE_PREV_SEQ = [False, True, False]
    mocker.patch("time.ticks_ms", time_mocker.tick)
    ctx.input.page_prev_event = mocker.MagicMock(side_effect=PAGE_PREV_SEQ)
    qr_capturer = QRCodeCapture(ctx)

    qr_code, qr_format = qr_capturer.qr_capture_loop()
    assert qr_code == None

    # Assert only one frame was processed
    ctx.display.to_landscape.assert_has_calls([mocker.call()])


def test_capture_qr_code_loop_skipping(mocker, m5stickv, tdata):
    from krux.pages.qr_capture import QRCodeCapture
    from krux.wdt import wdt

    ctx = create_ctx(mocker, None)

    # Mocking the snapshot method to return an animated QR code
    # Skipping every other frame
    mocker.patch.object(
        ctx.camera,
        "snapshot",
        new=snapshot_generator(
            outcome=SNAP_FIND_ANIMATED_SKIPPING,
            animated_qr=tdata.TEST_PARTS_FORMAT_PMOFN,
        ),
    )
    time_mocker = TimeMocker(1000)
    mocker.patch("time.ticks_ms", time_mocker.tick)
    # Use wdt as loop iteration counter
    spy_wdt = mocker.spy(wdt, "feed")
    qr_capturer = QRCodeCapture(ctx)

    qr_code, qr_format = qr_capturer.qr_capture_loop()
    assert qr_code == tdata.TEST_DATA_B58

    # Assert all frames were processed once
    ctx.display.to_landscape.assert_has_calls(
        [mocker.call() for _ in range(len(tdata.TEST_PARTS_FORMAT_PMOFN))]
    )
    # Assert looped 2 * fames count - 1
    spy_wdt.assert_has_calls(
        [mocker.call() for _ in range(len(tdata.TEST_PARTS_FORMAT_PMOFN) * 2 - 1)]
    )


def test_capture_qr_code_loop_duplicated_frames(mocker, m5stickv, tdata):
    from krux.pages.qr_capture import QRCodeCapture
    from krux.wdt import wdt

    ctx = create_ctx(mocker, None)

    # Mocking the snapshot method to return an animated QR code
    # Repeating once every frame
    mocker.patch.object(
        ctx.camera,
        "snapshot",
        new=snapshot_generator(
            outcome=SNAP_REPEAT_QRCODE,
            animated_qr=tdata.TEST_PARTS_FORMAT_PMOFN,
        ),
    )
    time_mocker = TimeMocker(1000)
    mocker.patch("time.ticks_ms", time_mocker.tick)
    # Use wdt as loop iteration counter
    spy_wdt = mocker.spy(wdt, "feed")
    qr_capturer = QRCodeCapture(ctx)

    qr_code, qr_format = qr_capturer.qr_capture_loop()
    assert qr_code == tdata.TEST_DATA_B58

    # Assert all frames were processed once
    ctx.display.to_landscape.assert_has_calls(
        [mocker.call() for _ in range(len(tdata.TEST_PARTS_FORMAT_PMOFN))]
    )
    # Assert looped 2 * fames count - 2
    spy_wdt.assert_has_calls(
        [mocker.call() for _ in range(len(tdata.TEST_PARTS_FORMAT_PMOFN) * 2 - 2)]
    )


def test_qr_str_to_bytes(mocker, m5stickv):
    from krux.pages.qr_capture import qr_str_to_bytes
    from uUR import UR

    # return any non-string input as is
    for input_data in [b"already bytes", UR("a-ur-type", b"cbor bytes")]:
        assert qr_str_to_bytes(input_data) == input_data

    # return ascii string as a str
    input_data = "".join([chr(i) for i in range(0, 128)])
    assert qr_str_to_bytes(input_data) == input_data

    # return a latin-1 string as bytes
    input_data = "".join([chr(i) for i in range(0, 256)])
    assert qr_str_to_bytes(input_data) == input_data.encode("latin-1")

    # return a utf-8 string as str
    input_data = "Hello, world! Привет, мир! こんにちは世界！"
    print("encoded:", input_data.encode())
    assert qr_str_to_bytes(input_data) == input_data


def _p4_context(mocker, touches):
    """A context whose touches are the area indexes given, None for no touch"""
    ctx = mocker.MagicMock()
    ctx.display.width.return_value = 320
    ctx.display.height.return_value = 480
    ctx.light = None
    ctx.camera.mode = 0
    ctx.input.enter_event.return_value = False
    ctx.input.page_event.return_value = False
    ctx.input.page_prev_event.return_value = False
    ctx.input.touch_event.side_effect = [t is not None for t in touches]
    ctx.input.touch.current_index.side_effect = [t for t in touches if t is not None]
    return ctx


def _drawn(lcd):
    return [c.args[2] for c in lcd.text.call_args_list]


def test_p4_leave_scan(mocker, p4_ws35):
    import lcd
    from krux.pages.qr_capture import QRCodeCapture

    ctx = _p4_context(mocker, [None, None, 0])
    ctx.camera.snapshot = snapshot_generator(outcome=DONT_FIND_ANYTHING)

    assert QRCodeCapture(ctx).qr_capture_loop() == (None, None)
    ctx.camera.stop_sensor.assert_called_once()
    ctx.camera.toggle_camera_mode.assert_not_called()
    ctx.input.touch.clear_regions.assert_called_once()
    # nothing about a PAGE button
    ctx.display.draw_hcentered_text.assert_not_called()
    assert _drawn(lcd) == ["Back", "Standard mode"]


def test_p4_scan_modes(mocker, p4_ws35):
    import lcd
    from krux.pages.qr_capture import QRCodeCapture

    ctx = _p4_context(mocker, [1, 1, 1, 0])
    ctx.camera.snapshot = snapshot_generator(outcome=DONT_FIND_ANYTHING)

    def toggle():
        ctx.camera.mode = {0: 1, 1: 4, 4: 0}[ctx.camera.mode]

    ctx.camera.toggle_camera_mode.side_effect = toggle
    QRCodeCapture(ctx).qr_capture_loop()
    names = [text for text in _drawn(lcd) if text != "Back"]
    assert names == [
        "Standard mode",
        "Anti-glare mode",
        "Zoomed mode",
        "Standard mode",
    ]


def test_p4_reads_animated_qr(mocker, p4_ws35, tdata):
    import lcd
    from krux.pages.qr_capture import QRCodeCapture
    from krux.qr import FORMAT_PMOFN

    ctx = _p4_context(mocker, [None] * 50)
    ctx.camera.snapshot = snapshot_generator(
        outcome=SNAP_ANIMATED_QR, animated_qr=tdata.TEST_PARTS_FORMAT_PMOFN
    )
    page = QRCodeCapture(ctx)
    result, qr_format = page.qr_capture_loop()
    assert result == tdata.TEST_DATA_B58
    assert qr_format == FORMAT_PMOFN
    # the ring is between the picture and the buttons
    rings = [call.args[1:3] for call in lcd.arc.call_args_list]
    assert rings and all(336 < y - r and y + r < 408 for y, r in rings)
    ctx.input.touch.clear_regions.assert_called_once()


def test_p4_scan_ring(mocker, p4_ws35):
    """Parts with a place of their own fill it, the others make one arc"""
    import lcd
    from krux import style_p4
    from krux.pages.qr_capture import QRCodeCapture

    ctx = _p4_context(mocker, [0])
    capture = QRCodeCapture(ctx)
    parser = mocker.MagicMock()
    parser.total_count.return_value = 4
    parser.parsed_count.return_value = 1

    def arcs():
        found = [call.args[4:] for call in lcd.arc.call_args_list]
        lcd.arc.reset_mock()
        return found

    arcs()
    capture.update_progress_other(parser, 2, None)
    assert arcs() == [(0, 360, style_p4.LINE), (180, 270, style_p4.HIGHLIGHT)]
    parser.parsed_count.return_value = 2
    capture.update_progress_other(parser, 0, 2)
    assert arcs() == [(0, 90, style_p4.HIGHLIGHT), (180, 270, style_p4.ACCENT)]
    assert _drawn(lcd)[-2:] == ["1 / 4", "2 / 4"]

    capture.ring_drawn = False
    parser.parsed_count.return_value = 5  # an estimate can run ahead
    capture.update_progress_ur(parser, None)
    assert arcs() == [(0, 360, style_p4.LINE), (0, 360, style_p4.ACCENT)]
    assert _drawn(lcd)[-1] == "100%"
    ctx.display.fill_rectangle.assert_not_called()
