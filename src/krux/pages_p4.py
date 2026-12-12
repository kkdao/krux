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
"""How the pages that place everything themselves look on the ESP32-P4
boards: the mnemonic editor, the metal backups and the dice.

Each function draws into the places its page works out, so what can be
touched, and where, stays in the page as on every other board.
"""

# pylint: disable=E1101
import lcd
from krux import style_p4 as style
from krux.krux_settings import t

# kinds of a small button
PLAIN = 0
MAIN = 1
RED = 2


def centered(x, width, middle, text, ink, font):
    """A text in the middle of a width"""
    text = style.fit(text, font, width)
    lcd.text(x + (width - lcd.text_width(text, font)) // 2, middle, text, ink, font)


def button(rect, label, kind=PLAIN, usable=True):
    """A button that fills a rectangle (x0, y0, x1, y1)"""
    x, y = rect[0], rect[1]
    width, height = rect[2] - x, rect[3] - y
    fill, line, ink = style.CARD, style.EDGE, style.ACCENT
    if not usable:
        line, ink = style.LINE, style.OFF
    elif kind == MAIN:
        fill, line, ink = style.ACCENT, None, style.MAIN_TEXT
    elif kind == RED:
        fill, line, ink = None, style.RED_LINE, style.RED_TEXT
    lcd.box(x, y, width, height, style.RADIUS, fill, line)
    centered(x + 4, width - 8, y + height // 2, label, ink, lcd.FONT_LABEL)


def esc_and_go(x, y, width, height, go_usable=True, go_label=None):
    """The two buttons below an editor. Returns where they are drawn."""
    half = (width - style.GAP) // 2
    places = [
        (x, y, x + half, y + height),
        (x + width - half, y, x + width, y + height),
    ]
    button(places[0], t("Esc"), RED)
    button(places[1], go_label or t("Go"), MAIN, go_usable)
    return places


def page_title(ctx, title, fingerprint=""):
    """What a page is, at its top, with the fingerprint on the right when
    there is one"""
    width = ctx.display.width()
    room = width - 2 * style.MARGIN
    if not fingerprint:
        centered(style.MARGIN, room, 20, title, style.TEXT, lcd.FONT_TITLE)
        return
    fingerprint = fingerprint[-8:]
    x = width - style.MARGIN - lcd.text_width(fingerprint, lcd.FONT_DATA)
    x -= style.FINGERPRINT_LEAD
    title = style.fit(title, lcd.FONT_TITLE, x - style.MARGIN - 8)
    lcd.text(style.MARGIN, 20, title, style.TEXT, lcd.FONT_TITLE)
    style.draw_fingerprint(x, 20, fingerprint)


EDITOR_TOP = 40


def draw_word_list(ctx, title, fingerprint, words, color_of, go_usable):
    """The words of a mnemonic as rows to touch, twelve to a column, with
    Esc and Go below. color_of gives the colour of a word's place."""
    page_title(ctx, title, fingerprint)
    width = ctx.display.width()
    y_go = ctx.display.height() - style.MARGIN - style.BUTTON
    step = (y_go - style.GAP - EDITOR_TOP) // 12
    bottom = EDITOR_TOP + 12 * step
    room = width - 2 * style.MARGIN
    lcd.box(
        style.MARGIN,
        EDITOR_TOP,
        room,
        bottom - EDITOR_TOP,
        style.RADIUS,
        style.CARD,
        style.EDGE,
    )
    columns = 2 if len(words) > 12 else 1
    column = room // columns
    for row in range(1, 12):
        y = EDITOR_TOP + row * step
        lcd.fill_rectangle(style.MARGIN + 10, y, room - 20, 1, style.LINE)
    if columns == 2:
        x = style.MARGIN + column
        lcd.fill_rectangle(x, EDITOR_TOP + 1, 1, bottom - EDITOR_TOP - 2, style.LINE)
    for i, word in enumerate(words):
        x = style.MARGIN + (i // 12) * column + 10
        middle = EDITOR_TOP + (i % 12) * step + step // 2 + 1
        number = str(i + 1)
        lcd.text(
            x + 18 - lcd.text_width(number, lcd.FONT_DATA),
            middle,
            number,
            style.NUMBER,
            lcd.FONT_DATA,
        )
        lcd.text(x + 28, middle, word, color_of(i), lcd.FONT_LABEL)
    buttons = esc_and_go(style.MARGIN, y_go, room, style.BUTTON, go_usable)

    # two places across, twelve rows and then Esc and Go
    touch = ctx.input.touch
    touch.set_regions(
        [0, width // 2, width],
        [EDITOR_TOP + i * step for i in range(13)] + [ctx.display.height()],
    )
    lights = []
    for i in range(24):
        y = EDITOR_TOP + (i // 2) * step
        x = style.MARGIN + (i % 2) * column if columns == 2 else style.MARGIN
        lights.append((x, y, x + column, y + step))
    touch.lights = lights + buttons


# The numbers stamped on a Stackbit plate, upper and lower row: 1 and 2 for
# the first digit, then 1, 2, 4 and 8 for each of the other three
PLATE = ((1, 1, 2, 1, 2, 1, 2), (2, 4, 8, 4, 8, 4, 8))


def draw_plate(x, y, step_x, step_y, number, digits):
    """One word as it is punched on a Stackbit plate. x and y are where the
    first cell starts, the word's number is in the cell before it."""
    lcd.box(
        x - step_x - 4,
        y - 2,
        8 * step_x + 8,
        2 * step_y + 4,
        style.RADIUS,
        style.CARD,
        style.EDGE,
    )
    big = step_x > 30
    font = lcd.FONT_TITLE if big else lcd.FONT_LABEL
    centered(x - step_x - 4, step_x, y + step_y, str(number), style.TEXT, font)
    for column in (0, 1, 3, 5):
        lcd.fill_rectangle(
            x + column * step_x - 1, y + 3, 1, 2 * step_y - 6, style.LINE
        )
    for row, marks in enumerate(PLATE):
        for column, mark in enumerate(marks):
            digit = digits[0] if column == 0 else digits[(column + 1) // 2]
            left, top = x + column * step_x, y + row * step_y
            ink = style.DIM
            if digit & mark:
                ink = style.BG
                size = min(step_x, step_y) - 3
                lcd.box(
                    left + (step_x - size) // 2,
                    top + (step_y - size) // 2,
                    size,
                    size,
                    size // 4,
                    style.HIGHLIGHT,
                )
            centered(left, step_x, top + step_y // 2, str(mark), ink, font)


def draw_plate_word(x, y, step_y, digits, word):
    """The number a word has in the list and the word, beside its plate"""
    lcd.text(x, y + step_y // 2, digits, style.HIGHLIGHT, lcd.FONT_DATA)
    lcd.text(x, y + step_y + step_y // 2, word, style.TEXT, lcd.FONT_LABEL)


def draw_dot_card(place, cells, is_set, title="", off=None):
    """A grid of cells in a card, with a dot in each one that is set. place
    is (x, y, cell width, cell height) of the grid and cells is (columns,
    rows). A title sits in a strip of its own above the grid. off tells the
    cells that cannot be used."""
    x, y, step_x, step_y = place
    columns, rows = cells
    width, height = columns * step_x, rows * step_y
    head = style.LINE_HEIGHT if title else 0
    lcd.box(x, y - head, width + 1, height + head + 1, 6, style.CARD, style.EDGE)
    if title:
        centered(x, width, y - head // 2, title, style.TEXT, lcd.FONT_LABEL)
        lcd.fill_rectangle(x + 1, y, width - 1, 1, style.LINE)
    for column in range(1, columns):
        lcd.fill_rectangle(x + column * step_x, y + 1, 1, height - 1, style.LINE)
    for row in range(1, rows):
        lcd.fill_rectangle(x + 1, y + row * step_y, width - 1, 1, style.LINE)
    size = max(min(step_x, step_y) * 5 // 8, 6)
    for row in range(rows):
        for column in range(columns):
            left, top = x + column * step_x, y + row * step_y
            if off and off(column, row):
                lcd.fill_rectangle(
                    left + 1, top + 1, step_x - 1, step_y - 1, style.LINE
                )
            if is_set(column, row):
                lcd.box(
                    left + (step_x - size) // 2 + 1,
                    top + (step_y - size) // 2 + 1,
                    size,
                    size,
                    size // 2,
                    style.HIGHLIGHT,
                )


def draw_weights(x, y, step_y, weights):
    """What each row of a grid counts, left of it, ending at x"""
    for row, weight in enumerate(weights):
        text = str(weight)
        lcd.text(
            x - lcd.text_width(text, lcd.FONT_DATA),
            y + row * step_y + step_y // 2,
            text,
            style.DIM,
            lcd.FONT_DATA,
        )


def draw_tiny_seed(place, first, numbers, off=None):
    """A Tinyseed plate: twelve words as rows of twelve bits. The worth of
    each column is written downwards above it, first is the number of the
    first word."""
    x, y, step_x, step_y = place
    for column in range(12):
        worth = str(2048 >> column)
        for i, figure in enumerate(worth):
            middle = y - 7 - (len(worth) - 1 - i) * 11
            centered(
                x + column * step_x, step_x, middle, figure, style.DIM, lcd.FONT_SMALL
            )
    draw_dot_card(
        place,
        (12, 12),
        lambda column, row: numbers[row] >> (11 - column) & 1,
        off=off,
    )
    draw_weights(x - 5, y, step_y, range(first, first + 12))


def draw_dice_progress(width, rolls, entropy, poor):
    """Two thin bars in the box above the keypad: the rolls made, and the
    entropy in them. rolls and entropy are parts of 1. They turn green once
    both are full, and the second is red while a pattern shows."""
    x, room = style.MARGIN + 12, width - 2 * style.MARGIN - 24
    done = rolls >= 1 and entropy >= 1
    inks = (
        style.CHARGE if done else style.TEXT,
        style.RED_TEXT if poor else (style.CHARGE if done else style.HIGHLIGHT),
    )
    for i, part in enumerate((rolls, entropy)):
        y = 63 + i * 5
        lcd.fill_rectangle(x, y, room, 3, style.LINE, 1)
        full = int(room * min(part, 1))
        if full:
            lcd.fill_rectangle(x, y, full, 3, inks[i], 1)


def draw_dice_bars(ctx, counts, title, entropy_line):
    """How often each side came up, as bars in a card"""
    page_title(ctx, title)
    width = ctx.display.width()
    top, bottom = 44, ctx.display.height() - 80
    lcd.box(
        style.MARGIN,
        top,
        width - 2 * style.MARGIN,
        bottom - top,
        style.RADIUS,
        style.CARD,
        style.EDGE,
    )
    room = width - 2 * style.MARGIN - 24
    highest = max(counts) or 1
    for i, count in enumerate(counts):
        left = i * room // len(counts)
        right = (i + 1) * room // len(counts)
        height = count * (bottom - top - 24) // highest
        if height:
            gap = 2 if len(counts) > 10 else 5
            lcd.fill_rectangle(
                style.MARGIN + 12 + left + gap,
                bottom - 12 - height,
                right - left - 2 * gap,
                height,
                style.ACCENT,
                3,
            )
    room = width - 2 * style.MARGIN
    centered(style.MARGIN, room, bottom + 34, entropy_line, style.TEXT, lcd.FONT_LABEL)


KEY_LINE = 16
STANDARD_SUFFIX = "/<0;1>/*"  # the receive and change addresses of a key


class KeyCard:
    """One key of a wallet that is being loaded: its letter, fingerprint and
    path, and below them all of its extended public key"""

    def __init__(self, ctx, letter, fingerprint, key, ink, note=""):
        self.width = ctx.display.width() - 2 * style.MARGIN
        self.letter = letter
        self.fingerprint = fingerprint
        self.ink = ink
        self.known = bool(key.origin)
        path = "m" + str(key.origin)[8:] if key.origin else note
        self.path, below = path, []
        room = self.width - 20
        if lcd.text_width(path, lcd.FONT_DATA) > room - 118 - 8:
            self.path = ""
            below = style.wrap(path, lcd.FONT_DATA, room)
        self.lines = [(line, ink) for line in below]
        if key.suffix != STANDARD_SUFFIX:
            # what follows the key decides every address of the wallet
            suffix = key.suffix or " (fixed)"
            for line in style.wrap(suffix, lcd.FONT_DATA, room):
                self.lines.append((line, style.RED_TEXT))
        for line in style.wrap(key.key.to_base58(), lcd.FONT_DATA, room):
            self.lines.append((line, ink))

    @property
    def height(self):
        """How much room the lines not drawn yet take"""
        return 30 + len(self.lines) * KEY_LINE + 6

    def draw(self, y, limit):
        """Draws the card with its top at y and as many of its lines as fit
        above limit. Those stay in lines that have no room. Returns where
        the card ends."""
        count = max((limit - y - 36) // KEY_LINE, 1)
        left = self.lines[count:]
        self.lines = self.lines[:count]
        height = self.height
        lcd.box(
            style.MARGIN,
            y,
            self.width,
            height,
            style.RADIUS,
            style.CARD,
            style.EDGE,
        )
        x, middle = style.MARGIN + 10, y + 17
        if self.letter:
            x += lcd.text(x, middle, self.letter, style.TEXT, lcd.FONT_TITLE) + 8
        if self.known:
            style.draw_fingerprint(x, middle, self.fingerprint[-8:])
        else:
            lcd.text(x, middle, self.fingerprint, self.ink, lcd.FONT_LABEL)
        right = style.MARGIN + self.width - 10
        lcd.text(
            right - lcd.text_width(self.path, lcd.FONT_DATA),
            middle,
            self.path,
            style.PATH,
            lcd.FONT_DATA,
        )
        for i, (line, ink) in enumerate(self.lines):
            lcd.text(style.MARGIN + 10, y + 38 + i * KEY_LINE, line, ink, lcd.FONT_DATA)
        self.lines = left
        return y + height


TXID_ROWS = 4  # of four groups of four characters


def final_txid(signer):
    """The ID a signed transaction will have, as bytes. None when it is not
    known yet: what old and nested addresses are spent with is part of the
    ID, and it is only put in place once all have signed."""
    from krux.key import P2WPKH, P2WSH, P2TR

    if signer.policy["type"] not in (P2WPKH, P2WSH, P2TR):
        return None
    return signer.psbt.tx.txid()


def draw_txid(ctx, txid, y, shade):
    """A card with a transaction's ID, in groups as addresses are shown"""
    from binascii import hexlify

    width = ctx.display.width() - 2 * style.MARGIN
    lcd.box(
        style.MARGIN,
        y,
        width,
        36 + TXID_ROWS * style.LINE_HEIGHT + 12,
        style.RADIUS,
        shade(style.CARD),
        shade(style.EDGE),
    )
    label = "Transaction ID"
    centered(style.MARGIN, width, y + 20, t(label), shade(style.DIM), lcd.FONT_SUB)
    txid = hexlify(txid).decode()
    step = lcd.string_width_px("00000")
    left = (ctx.display.width() - 4 * step + lcd.string_width_px("0")) // 2
    for i in range(16):
        lcd.draw_string(
            left + i % 4 * step,
            y + 36 + i // 4 * style.LINE_HEIGHT,
            txid[4 * i : 4 * i + 4],
            shade(style.TEXT if i % 2 else style.SIGNED),
            shade(style.CARD),
        )


def signed_page(ctx, signer=None):
    """Something was signed. For a transaction this page shows what leaves
    the wallet and its ID, to compare with the wallet software, and stays
    until it is touched."""
    from krux import motion_p4

    label = "Signed"
    if signer is None:
        if motion_p4.moves():
            y = ctx.display.height() // 2 - 80
            motion_p4.draw_tick(ctx, b"\x5a\x3c\x96", y, t(label))
            motion_p4.rest()
        return
    txid = final_txid(signer)
    y = motion_p4.draw_tick(ctx, txid or b"\x5a\x3c\x96", 72, t(label))

    def details(shade):
        if signer.spend_amount:
            from krux.format import format_btc
            from krux.psbt import BTC_SYMBOL
            from krux.settings import THIN_SPACE

            amount = BTC_SYMBOL + THIN_SPACE + format_btc(signer.spend_amount)
            width = ctx.display.width()
            x = (width - lcd.text_width(amount, lcd.FONT_BIG)) // 2
            lcd.text(x, y + 18, amount, shade(style.TEXT), lcd.FONT_BIG)
        if txid:
            draw_txid(ctx, txid, y + 48, shade)

    motion_p4.appear(ctx, details)
    ctx.input.wait_for_button()


def storage_note(ctx):
    """Says at start up when the board's storage could not be read. It is
    never wiped for that, as it may hold stored mnemonics."""
    import flash

    if flash.mounted:
        return
    title = "Storage could not be read"
    text = (
        "Nothing was erased. Restart to try again. "
        "To start over use Erase User's Data in Tools."
    )
    ctx.display.clear()
    ctx.display.draw_centered_text(t(title) + "\n\n" + t(text))
    ctx.input.wait_for_button()
