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
"""The wheel of names a setting is picked from on the ESP32-P4 boards."""

# pylint: disable=E1101
import time
import lcd
from krux import style_p4 as style
from krux.krux_settings import t

WHEEL_SLOTS = 5
WHEEL_STEP = 36


def _draw_wheel(ctx, names, index, top, height):
    """The names around the picked one, which sits in the middle"""
    width = ctx.display.width()
    slot = height // WHEEL_SLOTS
    lcd.fill_rectangle(0, top, width, height, style.BG)
    for place in range(WHEEL_SLOTS):
        i = index + place - WHEEL_SLOTS // 2
        y = top + place * slot
        picked = i == index
        if picked:
            lcd.box(
                style.MARGIN,
                y,
                width - 2 * style.MARGIN,
                slot,
                style.RADIUS,
                style.CARD,
                style.EDGE,
            )
            lcd.icon(
                width - style.MARGIN - 14 - style.ICON,
                y + (slot - style.ICON) // 2,
                "check",
                style.HIGHLIGHT,
            )
        if not 0 <= i < len(names):
            continue
        font = lcd.FONT_BIG if picked else lcd.FONT_TITLE
        near = abs(i - index) < 2
        ink = style.ACCENT if picked else (style.DIM if near else style.OFF)
        name = style.fit(names[i], font, width - 2 * style.MARGIN - 80)
        x = (width - lcd.text_width(name, font)) // 2
        lcd.text(x, y + slot // 2, name, ink, font)


def pick(ctx, title, names, index):
    """A wheel of names to swipe through. It moves with the finger, a tap
    on a name brings it to the middle. Returns the index picked, or None
    when left with the back arrow."""
    width, screen = ctx.display.width(), ctx.display.height()
    head = style.TOP_BAR + 6
    ctx.display.clear()
    lcd.box(
        style.MARGIN, head, style.HEAD, style.HEAD, style.RADIUS, style.CARD, style.EDGE
    )
    inset = (style.HEAD - style.ICON) // 2
    lcd.icon(style.MARGIN + inset, head + inset, "chevron-left", style.TEXT)
    title = style.fit(title, lcd.FONT_TITLE, width - 2 * style.MARGIN - style.HEAD - 10)
    lcd.text(
        style.MARGIN + style.HEAD + 12,
        head + style.HEAD // 2,
        title,
        style.TEXT,
        lcd.FONT_TITLE,
    )
    go_y = screen - style.MARGIN - style.BUTTON
    lcd.box(
        style.MARGIN,
        go_y,
        width - 2 * style.MARGIN,
        style.BUTTON,
        style.RADIUS,
        style.ACCENT,
    )
    go_text = t("Go")
    x = (width - lcd.text_width(go_text, lcd.FONT_TITLE)) // 2
    lcd.text(x, go_y + style.BUTTON // 2, go_text, style.MAIN_TEXT, lcd.FONT_TITLE)

    top = head + style.HEAD + style.GAP
    height = go_y - style.GAP - top
    slot = height // WHEEL_SLOTS
    ctx.input.touch.clear_regions()
    style.wait_for_no_finger(ctx)
    _draw_wheel(ctx, names, index, top, height)
    start, last = None, (0, 0)
    base = index
    dragged = False
    result = None
    while True:
        ctx.input.wdt_feed_inc_entropy()
        point = style.finger(ctx)
        if point:
            last = point
            if start is None:
                start, base, dragged = point, index, False
            moved = start[1] - point[1]
            if abs(moved) >= WHEEL_STEP // 2:
                dragged = True
            if dragged and start[1] < go_y:
                new = base + int(moved / WHEEL_STEP)
                new = min(max(new, 0), len(names) - 1)
                if new != index:
                    index = new
                    _draw_wheel(ctx, names, index, top, height)
        elif start is not None:
            if not dragged:
                if last[1] >= go_y - style.GAP:
                    from krux.motion_p4 import light

                    light(style.MARGIN, go_y, width - style.MARGIN, go_y + style.BUTTON)
                    result = index
                    break
                if last[1] < top:
                    if last[0] < style.MARGIN + style.HEAD + 12:
                        break
                else:
                    new = index + (last[1] - top) // slot - WHEEL_SLOTS // 2
                    if 0 <= new < len(names) and new != index:
                        index = new
                        _draw_wheel(ctx, names, index, top, height)
            start = None
        time.sleep_ms(10)
    ctx.input.reset_ios_state()
    return result
