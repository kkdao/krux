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
GATHER_FRAMES = 36  # bits fly in and become a fingerprint or a tick
SHEEN_FRAMES = 9  # a light runs over it once
REVEAL_REST_MS = 350  # the settled fingerprint stays at least this long
GLIDE_FRAMES = 14  # it moves to its place in the top bar
SIGNED_REST_MS = 450
APPEAR_FRAMES = 8
NUMBER_HEIGHT = 24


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


def mix(color, other, part, whole):
    """part of whole of the way from color to other, both as the screen's
    16 bit colours in Krux's byte order"""
    one, two = [((c & 0xFF) << 8) | (c >> 8) for c in (color, other)]
    value = 0
    for shift, bits in ((11, 0x1F), (5, 0x3F), (0, 0x1F)):
        start, end = (one >> shift) & bits, (two >> shift) & bits
        value |= (start + (end - start) * part // whole) << shift
    return ((value & 0xFF) << 8) | (value >> 8)


def _glide(start, end, frame, frames):
    """start to end, slow at both ends"""
    part = 1000 * frame // frames
    part = part * part * (3000 - 2 * part) // 1000000
    return start + (end - start) * part // 1000


def _gather(ctx, shape, number, place, ink, draw_more):
    """The bits of a number, given as bytes, fly in from all around and
    become a shape at place. draw_more(part, whole) draws what else is shown
    there."""
    for frame in range(1, GATHER_FRAMES + SHEEN_FRAMES + 1):
        if frame <= GATHER_FRAMES:
            moment = lcd.GATHER_WHOLE * frame // GATHER_FRAMES
        else:
            moment = lcd.GATHER_WHOLE + (lcd.GATHER_END - lcd.GATHER_WHOLE) * (
                frame - GATHER_FRAMES
            ) // (SHEEN_FRAMES)
        lcd.hold()
        try:
            lcd.gather(*place, shape, moment, number, style_p4.BG, ink, style_p4.TEXT)
            draw_more(min(frame, GATHER_FRAMES), GATHER_FRAMES)
        finally:
            lcd.show()
        ctx.input.wdt_feed_inc_entropy()
        time.sleep_ms(FRAME_MS)


def _glide_to_top_bar(ctx, number, icon, text):
    """The fingerprint and its number, boxes on the screen as (x, y, width,
    height), shrink into their places in the top bar of the next page"""
    if not lcd.keep():
        return
    middle = style_p4.TOP_BAR // 2
    x = style_p4.top_bar_fingerprint_x(ctx)
    size = style_p4.FINGERPRINT_ICON
    icon_end = (x, middle - size // 2, size, size)
    width = min(lcd.text_width(number, lcd.FONT_DATA), text[2])
    height = text[3] * width // text[2]
    text_end = (
        x + style_p4.FINGERPRINT_LEAD,
        middle - height // 2,
        width,
        height,
    )
    # the fingerprint is ahead, so that the number never runs into it
    ahead = GLIDE_FRAMES - 2
    places = (icon, text)
    for frame in range(1, GLIDE_FRAMES + 1):
        last, places = places, (
            tuple(
                _glide(a, b, min(frame, ahead), ahead) for a, b in zip(icon, icon_end)
            ),
            tuple(_glide(a, b, frame, GLIDE_FRAMES) for a, b in zip(text, text_end)),
        )
        lcd.hold()
        try:
            for box in last:
                lcd.fill_rectangle(*box, style_p4.BG)
            if frame < GLIDE_FRAMES:
                lcd.place(*icon, *places[0])
                lcd.place(*text, *places[1])
            else:
                # as the top bar draws it, so that it stands still from here
                style_p4.draw_fingerprint(x, middle, number)
        finally:
            lcd.show()
        ctx.input.wdt_feed_inc_entropy()
        time.sleep_ms(FRAME_MS)


def reveal_fingerprint(ctx):
    """A wallet was loaded: the bits of its fingerprint fly in and become
    one while the number settles. Both stand still for a moment, then move
    up to where the next page shows them in its top bar."""
    if not moves():
        return
    number = ctx.wallet.key.fingerprint_hex_str()
    width = ctx.display.width()
    size = lcd.gather_size("fingerprint")
    x = (width - size) // 2
    y = (ctx.display.height() - size - 24 - NUMBER_HEIGHT) // 2
    text_width = lcd.string_width_px(number)
    text_x = (width - text_width) // 2
    text_y = y + size + 24

    def draw_number(part, whole):
        settled = len(number) * part // whole
        # what is not settled yet runs through the digits, and is dim
        running = "".join(
            "%x" % ((7 * (part // 2) + 5 * i) % 16) for i in range(settled, len(number))
        )
        lcd.draw_string(
            text_x, text_y, number[:settled], style_p4.HIGHLIGHT, style_p4.BG
        )
        if running:
            running_x = text_x + lcd.string_width_px(number[:settled])
            lcd.draw_string(running_x, text_y, running, style_p4.OFF, style_p4.BG)

    fade()
    ctx.display.clear()
    _gather(
        ctx,
        "fingerprint",
        ctx.wallet.key.fingerprint,
        (x, y),
        style_p4.HIGHLIGHT,
        draw_number,
    )
    time.sleep_ms(REVEAL_REST_MS)
    _glide_to_top_bar(
        ctx,
        number,
        (x, y, size, size),
        (text_x, text_y, text_width, NUMBER_HEIGHT),
    )


def draw_tick(ctx, number, y, label):
    """Signed: the bits of a number, given as bytes, become a tick with its
    top at y, with a label below it. Returns where the label ends."""
    size = lcd.gather_size("signed")
    width = ctx.display.width()
    x = (width - size) // 2
    label_x = (width - lcd.text_width(label, lcd.FONT_TITLE)) // 2
    label_y = y + size + 26

    def draw_label(part, whole):
        # it comes up as the last bits land
        part = max(0, 3 * part - 2 * whole)
        ink = mix(style_p4.BG, style_p4.TEXT, part, whole)
        lcd.text(label_x, label_y, label, ink, lcd.FONT_TITLE)

    fade()
    ctx.display.clear()
    if moves():
        _gather(ctx, "signed", number, (x, y), style_p4.SIGNED, draw_label)
    else:
        colors = (style_p4.BG, style_p4.SIGNED, style_p4.TEXT)
        lcd.gather(x, y, "signed", lcd.GATHER_END, number, *colors)
        draw_label(1, 1)
    return label_y + 12


def rest():
    """What was drawn last stays for a moment"""
    time.sleep_ms(SIGNED_REST_MS)


def appear(ctx, draw):
    """Something comes up out of the background: draw(shade) draws it, with
    shade(color) giving each of its colours as it is at that moment"""
    frames = APPEAR_FRAMES if moves() else 1
    for frame in range(1, frames + 1):
        lcd.hold()
        try:
            # pylint: disable=cell-var-from-loop
            draw(lambda color: mix(style_p4.BG, color, frame, frames))
        finally:
            lcd.show()
        ctx.input.wdt_feed_inc_entropy()
        time.sleep_ms(FRAME_MS)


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
