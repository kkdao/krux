# The MIT License (MIT)

# Copyright (c) 2021-2026 Krux contributors

# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:

# The above copyright notice and this permission notice shall be included in
# all copies or substantial portions of the Software.

# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN
# THE SOFTWARE.
"""What moves on the screen of the ESP32-P4 touch boards.

Everything here is short, does nothing when the user switched animations
off, and never moves something that has to be checked: a fingerprint is
shown still and complete on the pages that ask about it. The fade and the
light are carried out by the lcd module while the page goes on.
"""

# pylint: disable=E1101
import time
import lcd
from krux import style_p4
from krux.krux_settings import Settings

TOUCH_LIGHT = style_p4.grey(18)
FRAME_MS = 24  # the least time one picture of a drawn motion stays
REVEAL_ICON = 72
REVEAL_FRAMES = 18
REVEAL_REST_MS = 450  # the settled fingerprint stays at least this long
TICK_FRAMES = 14
TICK_REST_MS = 450
TICK_RADIUS = 40


def moves():
    """Whether the user wants motion on the screen"""
    return Settings().appearance.animations


def fade():
    """The page now on the screen fades into the one drawn next"""
    if moves():
        lcd.fade()


def light(x0, y0, x1, y1):
    """Lights up what was touched, for a moment"""
    if moves():
        lcd.light(x0, y0, x1 - x0, y1 - y0, style_p4.RADIUS, TOUCH_LIGHT)


def light_touched(touch, i):
    """Lights up the touch area with this index"""
    places = touch.lights or touch.rects
    if places:
        if i < len(places) and places[i]:
            light(*places[i])
    elif len(touch.x_regions) > 1 and len(touch.y_regions) > 1:
        columns = len(touch.x_regions) - 1
        row, column = i // columns, i % columns
        if row + 1 < len(touch.y_regions):
            # a key is drawn 2 pixels inside its cell
            light(
                touch.x_regions[column] + 2,
                touch.y_regions[row] + 2,
                touch.x_regions[column + 1] - 2,
                touch.y_regions[row + 1] - 2,
            )


def reveal_fingerprint(ctx):
    """A wallet was loaded: its fingerprint opens from the middle and the
    number settles from left to right, then stays still for a moment"""
    if not moves():
        return
    number = ctx.wallet.key.fingerprint_hex_str()
    width = ctx.display.width()
    x = (width - REVEAL_ICON) // 2
    y = ctx.display.height() // 2 - REVEAL_ICON
    text_x = (width - lcd.string_width_px(number)) // 2
    text_y = y + REVEAL_ICON + 20
    fade()
    ctx.display.clear()
    for frame in range(1, REVEAL_FRAMES + 1):
        settled = len(number) * frame // REVEAL_FRAMES
        # what is not settled yet runs through the digits, and is dim
        running = "".join(
            "%x" % ((7 * frame + 5 * i) % 16) for i in range(settled, len(number))
        )
        lcd.hold()
        try:
            lcd.fill_rectangle(x, y, REVEAL_ICON, REVEAL_ICON, style_p4.BG)
            lcd.icon(
                x,
                y,
                "fingerprint",
                style_p4.HIGHLIGHT,
                REVEAL_ICON,
                REVEAL_ICON * frame // REVEAL_FRAMES * 3 // 4,
            )
            lcd.draw_string(
                text_x, text_y, number[:settled], style_p4.HIGHLIGHT, style_p4.BG
            )
            if running:
                running_x = text_x + lcd.string_width_px(number[:settled])
                lcd.draw_string(running_x, text_y, running, style_p4.OFF, style_p4.BG)
        finally:
            lcd.show()
        ctx.input.wdt_feed_inc_entropy()
        time.sleep_ms(FRAME_MS)
    time.sleep_ms(REVEAL_REST_MS)


def _part_of_line(x, y, start, end, part, whole):
    """Draws part of whole of one line of the tick"""
    lcd.stroke(
        x + start[0],
        y + start[1],
        x + start[0] + (end[0] - start[0]) * part // whole,
        y + start[1] + (end[1] - start[1]) * part // whole,
        5,
        style_p4.CHARGE,
    )


def draw_tick(ctx):
    """Signed: a ring closes and a tick is drawn in it"""
    if not moves():
        return
    x = ctx.display.width() // 2
    y = ctx.display.height() // 2 - TICK_RADIUS // 2
    # the tick's three corners, from the middle of the ring
    start, corner, end = (-17, 1), (-5, 13), (18, -11)
    ring_frames = TICK_FRAMES // 2
    short_frames = ring_frames + (TICK_FRAMES - ring_frames) // 3
    fade()
    ctx.display.clear()
    for frame in range(1, TICK_FRAMES + 1):
        lcd.hold()
        try:
            if frame <= ring_frames:
                lcd.arc(
                    x, y, TICK_RADIUS, 4, 0, 360 * frame // ring_frames, style_p4.CHARGE
                )
            else:
                # drawn again whole each time, so its edges stay smooth
                lcd.fill_rectangle(x - 24, y - 20, 50, 42, style_p4.BG)
                part = min(frame, short_frames) - ring_frames
                _part_of_line(x, y, start, corner, part, short_frames - ring_frames)
                if frame > short_frames:
                    part = frame - short_frames
                    _part_of_line(x, y, corner, end, part, TICK_FRAMES - short_frames)
        finally:
            lcd.show()
        ctx.input.wdt_feed_inc_entropy()
        time.sleep_ms(FRAME_MS)
    time.sleep_ms(TICK_REST_MS)


SCAN_RING = 24  # its radius
SCAN_RING_WIDTH = 6


def draw_scan_ring(middle, label, widest, total, parts, first=False):
    """How much of an animated QR code was read, below the camera picture:
    a ring with the parts given filled in, and a label after it. parts holds
    (from, up to, colour), counted from 0 and out of total. first is the
    first time it is drawn."""
    room = lcd.text_width(widest, lcd.FONT_TITLE)
    x = (lcd.width() - room - 12) // 2
    if first:
        lcd.arc(x, middle, SCAN_RING, SCAN_RING_WIDTH, 0, 360, style_p4.LINE)
    for start, end, color in parts:
        lcd.arc(
            x,
            middle,
            SCAN_RING,
            SCAN_RING_WIDTH,
            360 * start // total,
            360 * end // total,
            color,
        )
    x += SCAN_RING + 12
    lcd.fill_rectangle(x, middle - 12, room + 4, 24, style_p4.BG)
    lcd.text(x, middle, label, style_p4.TEXT, lcd.FONT_TITLE)
