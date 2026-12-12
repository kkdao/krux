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
"""The look of Krux on the ESP32-P4 touch boards.

Only those boards load this file. So far it draws menus: a top bar, a
heading with a back arrow, the main actions as buttons, the rest as rows
in a card, and what shuts down or wipes as a red button at the bottom.
What a menu holds and what each item does stays in the pages, as on every
other board.

Sizes are for a screen 320 pixels wide.
"""

# pylint: disable=E1101
import time
import lcd
from krux.auto_shutdown import auto_shutdown
from krux.input import BUTTON_TOUCH
from krux.kboard import kboard
from krux.krux_settings import Settings, ThemeSettings, t, locale_control


def grey(level):
    """A neutral grey, level 0 to 31, as the screen's 16 bit colour.
    Red and blue have 5 bits and green 6, so a grey picked as 0xRRGGBB can
    come out tinted."""
    value = (level << 11) | ((level * 2) << 5) | level
    return ((value & 0xFF) << 8) | (value >> 8)


def rgb(color):
    """0xRRGGBB as the screen's 16 bit colour, in Krux's byte order"""
    value = ((color >> 8) & 0xF800) | ((color >> 5) & 0x07E0) | ((color & 0xFF) >> 3)
    return ((value & 0xFF) << 8) | (value >> 8)


# The look's colours in the order use_theme takes them: the dark ones, and
# the ones of the light theme. Yellow is kept for what asks for care, such
# as a test network.
DARK = (
    grey(3),  # BG
    grey(4),  # CARD
    grey(6),  # LINE
    grey(30),  # TEXT
    grey(21),  # DIM
    grey(13),  # CHEVRON
    grey(9),  # OFF
    grey(2),  # MAIN_TEXT
    rgb(0xE9706F),  # RED_TEXT
    rgb(0x6A3030),  # RED_LINE
    rgb(0x3A2A10),  # PILL_BG
    rgb(0xF5B942),  # PILL_TEXT
    0xBD0E,  # HIGHLIGHT, LIGHTBLUE in themes.py
    grey(25),  # BATTERY
    rgb(0x34D399),  # CHARGE
)
LIGHT = (
    0xFFFF,  # plain white, which pages with QR codes look for
    rgb(0xEFEFEF),
    rgb(0xC6C6C6),
    grey(3),
    grey(10),
    grey(16),
    grey(19),
    grey(31),
    rgb(0xB3261E),
    rgb(0xE0A09C),
    rgb(0xFBE3B0),
    rgb(0x7A4A00),
    rgb(0x1A56C4),
    grey(8),
    rgb(0x12875A),
)
# What a theme colours, over one of the two above: the text of buttons and
# rows with the filled button, the border of boxes, the derivation path,
# and the numbers before the words
ACCENTS = {
    ThemeSettings.DARK_THEME_NAME: (grey(30), grey(6), grey(30), grey(21)),
    ThemeSettings.LIGHT_THEME_NAME: (grey(4), rgb(0xC6C6C6), grey(3), grey(10)),
    ThemeSettings.ORANGE_THEME_NAME: (
        rgb(0xF7931A),
        rgb(0x9A5E16),
        rgb(0xF7931A),
        rgb(0xF7931A),
    ),
    ThemeSettings.GREEN_THEME_NAME: (
        rgb(0x3DCB72),
        rgb(0x2A7F4A),
        rgb(0x3DCB72),
        rgb(0x3DCB72),
    ),
    ThemeSettings.PINK_THEME_NAME: (
        rgb(0xEE8FDD),
        rgb(0x92588A),
        rgb(0xEE8FDD),
        rgb(0xEE8FDD),
    ),
}


def use_theme(name):
    """Takes the colours of one of Krux's themes"""
    # pylint: disable=W0601
    global BG, CARD, LINE, TEXT, DIM, CHEVRON, OFF, MAIN_TEXT, RED_TEXT
    global RED_LINE, PILL_BG, PILL_TEXT, HIGHLIGHT, BATTERY, CHARGE, ACCENT, EDGE
    global PATH, NUMBER
    (
        BG,
        CARD,
        LINE,
        TEXT,
        DIM,
        CHEVRON,
        OFF,
        MAIN_TEXT,
        RED_TEXT,
        RED_LINE,
        PILL_BG,
        PILL_TEXT,
        HIGHLIGHT,
        BATTERY,
        CHARGE,
    ) = (
        LIGHT if name == ThemeSettings.LIGHT_THEME_NAME else DARK
    )
    ACCENT, EDGE, PATH, NUMBER = ACCENTS[name]


use_theme(ThemeSettings.DARK_THEME_NAME)


MARGIN = 16
TOP_BAR = 28
HEAD = 36
HERO = 46
HERO_LINE = "Load or create a wallet to begin."
BUTTON = 48
BIG_BUTTON = 56
RED_BUTTON = 44
GAP = 8
ROW_MIN = 44
ROW = 48
ROW_TALL = 56
ROW_SUB = 62
ROW_BIG = 60
ROW_MAX = 64
TILE_MIN = 56
BIG_ICON = 22
RADIUS = 9
ICON = 17
SCROLL_SLACK = 10  # how far a finger moves before it drags and not taps

ROW_ITEM = 0
MAIN_ITEM = 1
GHOST_ITEM = 2
RED_ITEM = 3

# What an item is drawn as, by its English label. Anything not here is a row.
ROLES = {
    "Load Mnemonic": MAIN_ITEM,
    "Sign": MAIN_ITEM,
    "Load Wallet": MAIN_ITEM,
    "Continue": MAIN_ITEM,
    "New Mnemonic": GHOST_ITEM,
    "Shutdown": RED_ITEM,
    "Reboot": RED_ITEM,
    "Factory Settings": RED_ITEM,
    "Erase User's Data": RED_ITEM,
}

# The icon of an item, by its English label.
ICONS = {
    "Load Mnemonic": "download",
    "New Mnemonic": "plus",
    "Settings": "sliders-horizontal",
    "Tools": "wrench",
    "About": "info",
    "Shutdown": "power",
    "Reboot": "rotate-ccw",
    "Backup Mnemonic": "file-text",
    "Extended Public Key": "key-round",
    "Wallet": "wallet",
    "Address": "qr-code",
    "Sign": "pen-line",
    "Wallet Descriptor": "file-text",
    "Passphrase": "lock",
    "Customize": "sliders-horizontal",
    "BIP85": "git-fork",
    "Mnemonic XOR": "blend",
    "Default Wallet": "wallet",
    "Security": "shield",
    "Hardware": "cpu",
    "Language": "globe",
    "Encryption": "lock",
    "Persist": "save",
    "Appearance": "contrast",
    "Factory Settings": "rotate-ccw",
    "Via Camera": "camera",
    "Via Manual Input": "pen-line",
    "From Storage": "hard-drive",
    "Erase User's Data": "hard-drive",
    "Device Tests": "cpu",
    "Datum Tool": "scan-line",
    "Descriptor Addresses": "qr-code",
    "Remove Mnemonic": "delete",
    "Via Words": "pen-line",
    "QR Code": "scan-qr-code",
    "Words": "pen-line",
    "Other Formats": "file-text",
    "Load Wallet": "check",
    "Continue": "check",
    "Wallet Options": "sliders-horizontal",
}

# A second, dimmer line under a row's label, by the English title of the
# menu and the English label of the row. English first: a language that has
# no translation of a line shows the row without it.
SUBS = {
    "Wallet": {
        "Wallet Descriptor": "Load or view descriptor",
        "Passphrase": "Add a BIP39 passphrase",
        "Customize": "Network, policy, path",
        "BIP85": "Derive child mnemonics",
        "Mnemonic XOR": "Split a seed with XOR",
    },
}


def translated(line):
    """A line of new text in the language in use, or None when that
    language has no translation of it yet"""
    text = t(line)
    if text == line and locale_control.translation:
        return None
    return text


# The labels of the menus a touch went through to reach the page now
# shown. A menu made while one of them runs takes the last as its heading.
titles = []


def english(label):
    """The English label a translated menu label stands for, if it is one
    this file knows"""
    for name in ICONS:
        if t(name) == label:
            return name
    return label


def fit(text, font, width):
    """The text, cut and ended with … when it is wider than width"""
    if lcd.text_width(text, font) <= width:
        return text
    while text and lcd.text_width(text + "…", font) > width:
        text = text[:-1]
    return text + "…"


FINGERPRINT_ICON = 20
FINGERPRINT_LEAD = 25  # the icon and the gap to the number after it


def draw_fingerprint(x, middle, number):
    """The fingerprint icon and the number after it, in one colour"""
    lcd.icon(
        x, middle - FINGERPRINT_ICON // 2, "fingerprint", HIGHLIGHT, FINGERPRINT_ICON
    )
    lcd.text(x + FINGERPRINT_LEAD, middle, number, HIGHLIGHT, lcd.FONT_DATA)


def draw_top_bar(ctx):
    """The bar along the top: network and fingerprint of the loaded wallet
    on the left, the battery on the right"""
    middle = TOP_BAR // 2
    if ctx.is_logged_in():
        x = MARGIN
        if ctx.wallet.key.network["name"] == "Testnet":
            width = lcd.text_width("Testnet", lcd.FONT_SMALL) + 12
            lcd.box(x, middle - 8, width, 16, 5, PILL_BG)
            lcd.text(x + 6, middle, "Testnet", PILL_TEXT, lcd.FONT_SMALL)
            x += width + 8
        draw_fingerprint(x, middle, ctx.wallet.key.fingerprint_hex_str())
    if kboard.has_battery and ctx.power_manager is not None:
        charge = ctx.power_manager.battery_charge_remaining()
        low = charge < 0.3 and not ctx.power_manager.usb_connected()
        x = ctx.display.width() - MARGIN - 4 - 21
        lcd.box(x, middle - 6, 21, 11, 3, None, BATTERY)
        lcd.fill_rectangle(x + 22, middle - 2, 2, 3, BATTERY)
        lcd.fill_rectangle(
            x + 3,
            middle - 3,
            int(15 * min(max(charge, 0), 1)),
            5,
            RED_TEXT if low else CHARGE,
        )


LINE_HEIGHT = 24

KEY = 0
KEY_DEL = 1
KEY_ESC = 2
KEY_GO = 3
KEY_MORE = 4


def wrap(text, font, width):
    """The text as lines no wider than width, broken at spaces and at the
    line ends it already has"""
    if isinstance(text, list):
        return text
    lines = []
    for part in text.split("\n"):
        line = ""
        for word in part.split(" "):
            trial = word if not line else line + " " + word
            if lcd.text_width(trial, font) <= width:
                line = trial
                continue
            if line:
                lines.append(line)
            # a word wider than a line is cut where it stops fitting
            while lcd.text_width(word, font) > width:
                cut = len(word) - 1
                while cut > 1 and lcd.text_width(word[:cut], font) > width:
                    cut -= 1
                lines.append(word[:cut])
                word = word[cut:]
            line = word
        lines.append(line)
    return lines


def draw_centered_lines(
    display, lines, y, color=None, font=lcd.FONT_TITLE, mark="", step=LINE_HEIGHT
):
    """Lines of text, each in the middle of the screen, the first one's
    row starting at y. A line that holds mark is drawn in the highlight
    colour up to the end of mark."""
    color = TEXT if color is None else color
    width = display.width()
    for i, line in enumerate(lines):
        if not line:
            continue
        x = max((width - lcd.text_width(line, font)) // 2, 0)
        middle = y + i * step + step // 2
        lcd.text(x, middle, line, color, font)
        if mark and mark in line:
            lcd.text(x, middle, line[: line.find(mark) + len(mark)], HIGHLIGHT, font)


def is_plain(text):
    """True for short lines a person reads. False when a line is long
    enough to be an address or a key, which stay in the font where every
    letter is as wide as the next"""
    return all(len(line) <= 34 for line in text.split("\n"))


# What Krux writes before amounts, fingerprints and paths
DATA_MARKS = "₿⊚↳"


def is_message(text, mark=""):
    """True for a text that only tells something. False for one that holds
    what a user compares or types: an amount, an address, a hash, a path.
    Those keep the font where every letter is as wide as the next, and the
    place Krux puts them, since some pages draw parts of them once more."""
    if not isinstance(text, str) or mark not in ("", ":"):
        return False
    if any(char.isdigit() or char in DATA_MARKS for char in text):
        return False
    if lcd.string_has_wide_glyph(text):
        return False
    return all(len(word) <= 20 for word in text.replace("\n", " ").split(" "))


def draw_message(display, text, color=None, mark=""):
    """A message in the middle of the screen, larger when it is short.
    Returns how many of Krux's text rows it takes."""
    width, height = display.width(), display.height()
    font, step = lcd.FONT_BIG, 30
    lines = wrap(text, font, width - 2 * MARGIN)
    if len(lines) > 5:
        font, step = lcd.FONT_TITLE, LINE_HEIGHT
        lines = wrap(text, font, width - 2 * MARGIN)
    top = max((height - len(lines) * step) // 2, 0)
    draw_centered_lines(display, lines, top, color, font, mark, step)
    return (len(lines) * step + LINE_HEIGHT - 1) // LINE_HEIGHT


def draw_wallet_box(ctx, info, fingerprint):
    """The card with a wallet's details, as lines in the middle. Returns
    where it ends."""
    lines = [line for line in info.split("\n") if line]
    top = 10
    height = (len(lines) + 1) * 23 + 14
    lcd.box(MARGIN, top, ctx.display.width() - 2 * MARGIN, height, RADIUS, CARD, EDGE)
    width = ctx.display.width()
    y = top + 7 + 11
    size = lcd.text_width(fingerprint, lcd.FONT_DATA) + FINGERPRINT_LEAD
    draw_fingerprint((width - size) // 2, y, fingerprint)
    for line in lines:
        y += 23
        font = lcd.FONT_LABEL
        # a test network stands out, as in the top bar
        ink = PILL_TEXT if line in ("Testnet", "Regtest", "Signet") else TEXT
        if "m/" in line:
            # the arrow Krux puts before a path is not in this font
            line = line[line.find("m/") :]
            font, ink = lcd.FONT_DATA, PATH
        line = fit(line, font, width - 4 * MARGIN)
        lcd.text((width - lcd.text_width(line, font)) // 2, y, line, ink, font)
    return top + height


def pair_buttons(ctx, left, right):
    """Two buttons side by side at the bottom of the screen, the right one
    the main one. Returns where they start."""
    width = ctx.display.width()
    y = ctx.display.height() - MARGIN - BUTTON
    half = (width - 2 * MARGIN - GAP) // 2
    lcd.box(MARGIN, y, half, BUTTON, RADIUS, CARD, EDGE)
    left = fit(left, lcd.FONT_LABEL, half - 16)
    lcd.text(
        MARGIN + (half - lcd.text_width(left, lcd.FONT_LABEL)) // 2,
        y + BUTTON // 2,
        left,
        ACCENT,
        lcd.FONT_LABEL,
    )
    x = width - MARGIN - half
    lcd.box(x, y, half, BUTTON, RADIUS, ACCENT)
    right = fit(right, lcd.FONT_LABEL, half - 16)
    lcd.text(
        x + (half - lcd.text_width(right, lcd.FONT_LABEL)) // 2,
        y + BUTTON // 2,
        right,
        MAIN_TEXT,
        lcd.FONT_LABEL,
    )
    return y


def pair_lights(ctx, y):
    """Where the two buttons of pair_buttons are drawn"""
    width = ctx.display.width()
    half = (width - 2 * MARGIN - GAP) // 2
    return [
        (MARGIN, y, MARGIN + half, y + BUTTON),
        (width - MARGIN - half, y, width - MARGIN, y + BUTTON),
    ]


# What camera_touch answers
TOUCH_LEFT = 0
TOUCH_RIGHT = 1
TOUCH_ABOVE = 2


def camera_buttons(ctx, left, right, picture=False):
    """The two buttons below a live picture, with their touch areas. With
    picture set, the screen above them answers to a touch too."""
    top = pair_buttons(ctx, left, right) - GAP
    width, height = ctx.display.width(), ctx.display.height()
    areas = [(0, top, width // 2, height), (width // 2, top, width, height)]
    if picture:
        areas.append((0, 0, width, top))
    ctx.input.touch.set_rects(areas, pair_lights(ctx, top + GAP) + [None])


def capture_label():
    """What the button that takes the picture says. New text, in English
    until it is translated."""
    label = "Capture"
    return t(label)


def camera_touch(ctx):
    """Which of the areas camera_buttons set was touched since the last
    call, None for none of them"""
    if not ctx.input.touch_event():
        return None
    from krux.motion_p4 import light_touched

    touched = ctx.input.touch.current_index()
    light_touched(ctx.input.touch, touched)
    return touched


def prompt(ctx, text, offset_y=0, highlight_prefix=""):
    """Asks Yes or No: the question where Krux puts it, the two answers as
    buttons at the bottom. Returns True for Yes."""
    width = ctx.display.width()
    lines = wrap(text, lcd.FONT_TITLE, width - 2 * MARGIN)
    top = pair_buttons(ctx, t("No"), t("Yes"))
    # as in Krux, a question of several lines grows upwards from its place
    y = offset_y - (len(lines) - 1) * LINE_HEIGHT
    y = max(min(y, top - GAP - len(lines) * LINE_HEIGHT), 0)
    draw_centered_lines(ctx.display, lines, y, mark=highlight_prefix)
    touch = ctx.input.touch
    while True:
        # the left half answers No, the right half Yes
        touch.set_regions([0, width // 2, width], [top - GAP, ctx.display.height()])
        touch.lights = pair_lights(ctx, top)
        if ctx.input.wait_for_button() == BUTTON_TOUCH:
            answer = bool(touch.current_index())
            touch.clear_regions()
            return answer


# The languages by their own names. Japanese, Korean and Chinese are left
# out of the choice until the fonts on these boards have their letters.
LANGUAGES = {
    "en-US": "English",
    "de-DE": "Deutsch",
    "es-MX": "Español",
    "fr-FR": "Français",
    "nl-NL": "Nederlands",
    "pt-BR": "Português",
    "ru-RU": "Русский",
    "tr-TR": "Türkçe",
    "vi-VN": "Tiếng Việt",
}


def value_name(setting, value):
    """What a setting's value is called on the screen"""
    if setting.attr == "locale":
        return LANGUAGES.get(value, value)
    if setting.attr == "network":
        return {"main": "Mainnet", "test": "Testnet"}.get(value, value)
    if value is True:
        return t("Yes")
    if value is False:
        return t("No")
    return str(value)


def choices(setting):
    """The values of a setting that can be picked on these boards"""
    values = list(setting.categories)
    if setting.attr == "locale":
        values = [value for value in values if value in LANGUAGES]
    return values


WHEEL_SLOTS = 5
WHEEL_STEP = 36


def _draw_wheel(ctx, names, index, top, height):
    """The names around the picked one, which sits in the middle"""
    width = ctx.display.width()
    slot = height // WHEEL_SLOTS
    lcd.fill_rectangle(0, top, width, height, BG)
    for place in range(WHEEL_SLOTS):
        i = index + place - WHEEL_SLOTS // 2
        y = top + place * slot
        picked = i == index
        if picked:
            lcd.box(MARGIN, y, width - 2 * MARGIN, slot, RADIUS, CARD, EDGE)
            lcd.icon(
                width - MARGIN - 14 - ICON, y + (slot - ICON) // 2, "check", HIGHLIGHT
            )
        if not 0 <= i < len(names):
            continue
        font = lcd.FONT_BIG if picked else lcd.FONT_TITLE
        near = abs(i - index) < 2
        ink = ACCENT if picked else (DIM if near else OFF)
        name = fit(names[i], font, width - 2 * MARGIN - 80)
        x = (width - lcd.text_width(name, font)) // 2
        lcd.text(x, y + slot // 2, name, ink, font)


def finger(ctx):
    """Where the screen is touched right now, or None"""
    point = ctx.input.touch.touch_driver.current_point()
    if not isinstance(point, tuple):
        return None
    if Settings().is_flipped_orientation():
        return (ctx.display.width() - point[0], ctx.display.height() - point[1])
    return point


def wait_for_no_finger(ctx):
    """The finger that opened a page may still be down when it is drawn"""
    while finger(ctx):
        ctx.input.wdt_feed_inc_entropy()
        time.sleep_ms(10)


def pick(ctx, title, names, index):
    """A wheel of names to swipe through. It moves with the finger, a tap
    on a name brings it to the middle. Returns the index picked, or None
    when left with the back arrow."""
    width, screen = ctx.display.width(), ctx.display.height()
    head = TOP_BAR + 6
    ctx.display.clear()
    lcd.box(MARGIN, head, HEAD, HEAD, RADIUS, CARD, EDGE)
    inset = (HEAD - ICON) // 2
    lcd.icon(MARGIN + inset, head + inset, "chevron-left", TEXT)
    title = fit(title, lcd.FONT_TITLE, width - 2 * MARGIN - HEAD - 10)
    lcd.text(MARGIN + HEAD + 12, head + HEAD // 2, title, TEXT, lcd.FONT_TITLE)
    go_y = screen - MARGIN - BUTTON
    lcd.box(MARGIN, go_y, width - 2 * MARGIN, BUTTON, RADIUS, ACCENT)
    go_text = t("Go")
    x = (width - lcd.text_width(go_text, lcd.FONT_TITLE)) // 2
    lcd.text(x, go_y + BUTTON // 2, go_text, MAIN_TEXT, lcd.FONT_TITLE)

    top = head + HEAD + GAP
    height = go_y - GAP - top
    slot = height // WHEEL_SLOTS
    ctx.input.touch.clear_regions()
    wait_for_no_finger(ctx)
    _draw_wheel(ctx, names, index, top, height)
    start, last = None, (0, 0)
    base = index
    dragged = False
    result = None
    while True:
        ctx.input.wdt_feed_inc_entropy()
        point = finger(ctx)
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
                if last[1] >= go_y - GAP:
                    from krux.motion_p4 import light

                    light(MARGIN, go_y, width - MARGIN, go_y + BUTTON)
                    result = index
                    break
                if last[1] < top:
                    if last[0] < MARGIN + HEAD + 12:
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


def draw_keypad_head(ctx, title, field):
    """Above a keypad: what is being asked for, and what was typed so far
    in a box"""
    width = ctx.display.width()
    room = width - 2 * MARGIN
    lcd.text(MARGIN, 16, fit(title, lcd.FONT_LABEL, room), DIM, lcd.FONT_LABEL)
    lcd.box(MARGIN, 30, room, 44, RADIUS, CARD, EDGE)
    shown = field
    room -= 28
    if lcd.text_width(shown, lcd.FONT_TITLE) > room:
        # the end of what was typed is what matters
        while shown and lcd.text_width("…" + shown, lcd.FONT_TITLE) > room:
            shown = shown[1:]
        shown = "…" + shown
    end = MARGIN + 12 + lcd.text(MARGIN + 12, 52, shown, TEXT, lcd.FONT_TITLE)
    lcd.fill_rectangle(end + 3, 43, 2, 18, HIGHLIGHT)


def draw_key(x, y, width, height, label, kind=KEY, usable=True):
    """One key of a keypad, in the cell Krux's own layout gives it"""
    middle = y + height // 2
    if not usable:
        font = lcd.FONT_TITLE
        lcd.text(
            x + (width - lcd.text_width(label, font)) // 2, middle, label, OFF, font
        )
        return
    fill, line, ink, font = CARD, LINE, TEXT, lcd.FONT_TITLE
    if kind == KEY_GO:
        fill, line, ink, font = ACCENT, None, MAIN_TEXT, lcd.FONT_LABEL
    elif kind == KEY_ESC:
        fill, line, ink, font = None, RED_LINE, RED_TEXT, lcd.FONT_LABEL
    elif kind == KEY_MORE:
        fill, line, ink, font = None, LINE, HIGHLIGHT, lcd.FONT_LABEL
    lcd.box(x + 2, y + 2, width - 4, height - 4, 7, fill, line)
    if kind == KEY_DEL:
        lcd.icon(x + (width - ICON) // 2, middle - ICON // 2, "delete", ink)
        return
    label = fit(label, font, width - 8)
    lcd.text(x + (width - lcd.text_width(label, font)) // 2, middle, label, ink, font)


def draw_words(ctx, title, fingerprint, words):
    """The words of a mnemonic on one screen: numbered, in two columns
    inside a card, the first half on the left. Room is left below for the
    question or the button that follows."""
    width = ctx.display.width()
    lcd.text(MARGIN, 22, fit(title, lcd.FONT_TITLE, width // 2), TEXT, lcd.FONT_TITLE)
    if fingerprint:
        fingerprint = fingerprint[-8:]
        x = width - MARGIN - lcd.text_width(fingerprint, lcd.FONT_DATA)
        draw_fingerprint(x - FINGERPRINT_LEAD, 22, fingerprint)
    top = 40
    bottom = ctx.display.height() - MARGIN - BUTTON - GAP - LINE_HEIGHT - GAP
    lcd.box(MARGIN, top, width - 2 * MARGIN, bottom - top, RADIUS, CARD, EDGE)
    rows = (len(words) + 1) // 2
    if not rows:
        return
    column = (width - 2 * MARGIN) // 2
    lcd.fill_rectangle(MARGIN + column, top + 10, 1, bottom - top - 20, LINE)
    room = bottom - top - 12
    font = lcd.FONT_TITLE if room // rows >= 36 else lcd.FONT_LABEL
    for i, word in enumerate(words):
        x = MARGIN + (i // rows) * column + 10
        middle = top + 6 + (i % rows) * room // rows + room // rows // 2
        number = str(i + 1)
        lcd.text(
            x + 18 - lcd.text_width(number, lcd.FONT_DATA),
            middle,
            number,
            NUMBER,
            lcd.FONT_DATA,
        )
        lcd.text(x + 26, middle, fit(word, font, column - 26 - 16), TEXT, font)


class MenuLook:
    """Draws one Menu and tells the touch code where its items are"""

    def __init__(self, menu, has_back, title=None, offset=None):
        self.menu = menu
        self.has_back = has_back
        # A menu below something its page drew first starts at offset, has
        # no top bar and no heading, and its way back is a button at the
        # bottom
        self.offset = offset
        if offset is not None:
            title = None
        elif title is None and titles:
            title = titles[-1]
        self.title = title
        # The last entry of a menu with a way back is that way back. It is
        # drawn as the arrow in the heading, on every page of the menu.
        self.items = menu.menu[:-1] if has_back else menu.menu
        self.rows_per_page = 1
        # rows too many to keep their text big go side by side, as tiles
        self.tiles = False
        # a list too long for the screen scrolls with the finger
        self.scrolls = False
        self.scrolled = 0
        # what a setting is set to now, by label, drawn under the label
        self.values = {}
        self.page_size = self._page_size()

    def fade(self):
        """The page now on the screen fades into the one drawn next"""
        from krux.motion_p4 import fade

        fade()

    def _has_head(self):
        if self.offset is not None:
            return False
        return self.has_back or self.title is not None

    def _back_below(self):
        """The way back is a button at the bottom, not an arrow"""
        return self.offset is not None and self.has_back

    def _first_y(self):
        """Where the items start, below the top bar and the heading"""
        if self.offset is not None:
            return self.offset + GAP
        if self._has_head():
            return TOP_BAR + 6 + HEAD + GAP
        if self.menu.ctx.wallet is None and translated(HERO_LINE):
            return TOP_BAR + HERO
        return TOP_BAR + 12

    def _button_height(self):
        if self._has_head() or self.offset is not None:
            return BUTTON
        return BIG_BUTTON

    def set_values(self, values):
        """Shows under each label what that setting is set to. Values are
        functions, asked again each time the menu is drawn."""
        self.values = values
        self.tiles = False
        self.scrolls = False
        self.page_size = self._page_size()

    def _sub(self, label):
        """The second line of a row, or None"""
        if label in self.values:
            return self.values[label]()
        for title, lines in SUBS.items():
            if self.title == t(title):
                line = lines.get(english(label))
                return translated(line) if line else None
        return None

    def _roles(self, items):
        return [ROLES.get(english(item[0]), ROW_ITEM) for item in items]

    def _page_size(self):
        """How many items one page holds, with the rows at their smallest"""
        roles = self._roles(self.items)
        rows = roles.count(ROW_ITEM)
        if not rows:
            return max(len(roles), 1)
        buttons = roles.count(MAIN_ITEM) + roles.count(GHOST_ITEM)
        reds = roles.count(RED_ITEM)
        top = self._first_y() + buttons * (self._button_height() + GAP)
        if buttons:
            top += GAP
        bottom = self.menu.ctx.display.height() - MARGIN
        if self._back_below():
            reds += 1
        if reds:
            bottom -= reds * (RED_BUTTON + GAP) + GAP
        room = bottom - top
        if any(self._sub(item[0]) for item in self.items):
            fit_rows = room // ROW_SUB
        elif rows * ROW_BIG <= room:
            fit_rows = rows
        elif not all(
            english(item[0]) in ICONS
            for item in self.items
            if ROLES.get(english(item[0]), ROW_ITEM) == ROW_ITEM
        ):
            # names made at run time (files, addresses) need the whole width
            fit_rows = room // ROW_MIN
        else:
            # two columns, so the text stays as big as in a short menu
            self.tiles = True
            fit_rows = 2 * ((room + GAP) // (TILE_MIN + GAP))
        if fit_rows < rows == len(roles) and self.offset is None:
            self.scrolls = True
            self.tiles = False
            return rows
        # how many rows a full page holds: a page with fewer keeps their size
        self.rows_per_page = min(max(fit_rows, 1), rows)
        return buttons + reds + self.rows_per_page

    def _button(self, y, height, item, role, icon=None):
        """One button across the screen, its icon and label in the middle"""
        label, action = item
        width = self.menu.ctx.display.width() - 2 * MARGIN
        if role == MAIN_ITEM:
            fill, line, ink = ACCENT, None, MAIN_TEXT
        elif role == RED_ITEM:
            fill, line, ink = None, RED_LINE, RED_TEXT
        else:
            fill, line, ink = CARD, EDGE, ACCENT
        tint = TEXT if ink == ACCENT else ink
        if action is None:
            fill, line, ink, tint = None, EDGE, OFF, OFF
        lcd.box(MARGIN, y, width, height, RADIUS, fill, line)
        icon = icon or ICONS.get(english(label))
        font = lcd.FONT_TITLE if height == BIG_BUTTON else lcd.FONT_LABEL
        label = fit(label, font, width - 3 * MARGIN)
        content = lcd.text_width(label, font) + (ICON + GAP if icon else 0)
        x = MARGIN + (width - content) // 2
        middle = y + height // 2
        if icon:
            lcd.icon(x, middle - ICON // 2, icon, tint)
            x += ICON + GAP
        lcd.text(x, middle, label, ink, font)

    def _head(self):
        """The heading: the back arrow, the title, and the page number of a
        menu that has more than one page"""
        y = TOP_BAR + 6
        x = MARGIN
        width = self.menu.ctx.display.width()
        if self.has_back:
            lcd.box(x, y, HEAD, HEAD, RADIUS, CARD, EDGE)
            lcd.icon(
                x + (HEAD - ICON) // 2, y + (HEAD - ICON) // 2, "chevron-left", TEXT
            )
            x += HEAD + 12
        right = width - MARGIN
        if len(self.items) > self.page_size:
            view = self.menu.menu_view
            pages = (len(self.items) + self.page_size - 1) // self.page_size
            tag = "%d / %d" % (view.offset // self.page_size + 1, pages)
            tag_width = lcd.text_width(tag, lcd.FONT_SMALL) + 14
            right -= tag_width
            lcd.box(right, y + 8, tag_width, 20, 6, None, EDGE)
            lcd.text(right + 7, y + 18, tag, DIM, lcd.FONT_SMALL)
            right -= 10
        if self.title:
            title = fit(self.title, lcd.FONT_TITLE, right - x)
            lcd.text(x, y + HEAD // 2, title, TEXT, lcd.FONT_TITLE)

    def _is_opening(self):
        """The first menu of all, before a wallet is loaded"""
        return (
            self.offset is None
            and not self._has_head()
            and self.menu.ctx.wallet is None
        )

    def _hero(self):
        """What to do on the opening screen, where other menus have a heading"""
        line = translated(HERO_LINE)
        if not line:
            return
        width = self.menu.ctx.display.width() - 2 * MARGIN
        line = fit(line, lcd.FONT_TITLE, width)
        x = MARGIN + (width - lcd.text_width(line, lcd.FONT_TITLE)) // 2
        lcd.text(x, TOP_BAR + HERO // 2 - GAP // 2, line, TEXT, lcd.FONT_TITLE)

    def _tiles(self, top, bottom, rows):
        """Rows side by side, two to a line, each a card of its own with
        its icon above its label. Returns where each one is."""
        full = self.menu.ctx.display.width() - 2 * MARGIN
        count = max(len(rows), self.rows_per_page)
        lines = (count + 1) // 2
        height = (bottom - top - (lines - 1) * GAP) // lines
        half = (full - GAP) // 2
        icons = [ICONS.get(english(item[0])) for item in rows]
        places = []
        for i, (label, action) in enumerate(rows):
            x = MARGIN + (i % 2) * (half + GAP)
            y = top + (i // 2) * (height + GAP)
            # the odd one out at the end takes the whole line
            width = full if i % 2 == 0 and i == len(rows) - 1 else half
            lcd.box(x, y, width, height, RADIUS, CARD if action else None, EDGE)
            ink = ACCENT if action else OFF
            font = lcd.FONT_TITLE
            if lcd.text_width(label, font) > width - 24:
                font = lcd.FONT_LABEL
            label = fit(label, font, width - 24)
            if any(icons):
                block = y + (height - BIG_ICON - 8 - 12) // 2
                if icons[i]:
                    lcd.icon(x + 12, block, icons[i], TEXT if action else OFF, BIG_ICON)
                lcd.text(x + 12, block + BIG_ICON + 8 + 6, label, ink, font)
                if action:
                    lcd.icon(
                        x + width - 12 - 14, block + 4, "chevron-right", CHEVRON, 14
                    )
            else:
                lcd.text(x + 12, y + height // 2, label, ink, font)
            places.append((x, y, x + width, y + height))
        return places

    def _row(self, y, height, item, sub, font, size, lead):
        """One row: its icon, its label with a line under it or none, and
        the arrow of a row that opens something"""
        label, action = item
        width = self.menu.ctx.display.width() - 2 * MARGIN
        middle = y + height // 2
        x = MARGIN + 14
        icon = ICONS.get(english(label))
        if icon:
            lcd.icon(x, middle - size // 2, icon, TEXT if action else OFF, size)
        room = width - 14 - lead - 14 - 14 - 8
        ink = ACCENT if action else OFF
        if sub:
            lcd.text(x + lead, middle - 10, fit(label, font, room), ink, font)
            # the small font only for a line that would not fit
            small = lcd.FONT_LABEL
            if lcd.text_width(sub, small) > room:
                small = lcd.FONT_SUB
            lcd.text(
                x + lead,
                middle + 12,
                fit(sub, small, room),
                DIM if action else OFF,
                small,
            )
        else:
            lcd.text(x + lead, middle, fit(label, font, room), ink, font)
        if action:
            lcd.icon(MARGIN + width - 14 - 14, middle - 7, "chevron-right", CHEVRON, 14)

    def _list_place(self):
        """Where a list that scrolls starts and ends, and its rows' height"""
        height = ROW
        if any(self._sub(item[0]) for item in self.items):
            height = ROW_SUB
        return self._first_y(), self.menu.ctx.display.height() - MARGIN, height

    def _draw_list(self):
        """The part of a long list now in view. A row can be cut by the
        edge of the card, and a bar on its right tells the place."""
        top, bottom, height = self._list_place()
        width = self.menu.ctx.display.width() - 2 * MARGIN
        room = bottom - top
        total = height * len(self.items)
        lead = 0
        if any(ICONS.get(english(item[0])) for item in self.items):
            lead = ICON + 12
        lcd.hold()
        try:
            lcd.box(MARGIN, top, width, room, RADIUS, CARD, EDGE)
            lcd.window(top + 1, bottom - 1)
            first = self.scrolled // height
            last = min((self.scrolled + room - 1) // height + 1, len(self.items))
            for i in range(first, last):
                y = top + i * height - self.scrolled
                # not where the card's corners are round
                if i and top + RADIUS <= y <= bottom - RADIUS:
                    lcd.fill_rectangle(MARGIN + 1, y, width - 2, 1, LINE)
                item = self.items[i]
                sub = self._sub(item[0])
                self._row(y, height, item, sub, lcd.FONT_LABEL, ICON, lead)
            track = room - 2 * RADIUS
            size = max(track * room // total, 20)
            place = (track - size) * self.scrolled // (total - room)
            lcd.box(MARGIN + width - 6, top + RADIUS + place, 3, size, 1, CHEVRON)
        finally:
            lcd.window()
            lcd.show()

    def _scroll_to(self, place):
        """Moves a long list. True when it was not there already."""
        top, bottom, height = self._list_place()
        furthest = height * len(self.items) - (bottom - top)
        place = min(max(place, 0), furthest)
        if place == self.scrolled:
            return False
        self.scrolled = place
        self._draw_list()
        return True

    def _touched(self, point):
        """The entry of a long list at a point. The way back answers as the
        one after the last."""
        top, bottom, height = self._list_place()
        if point[1] < top:
            if self.has_back and point[0] < MARGIN + HEAD + 12 and point[1] >= TOP_BAR:
                return len(self.items)
            return None
        if point[1] >= bottom:
            return None
        return (self.scrolled + point[1] - top) // height

    def _light_entry(self, index):
        """Lights up an entry of a long list, or the way back"""
        from krux.motion_p4 import light

        top, bottom, height = self._list_place()
        if index == len(self.items):
            light(MARGIN, TOP_BAR + 6, MARGIN + HEAD, TOP_BAR + 6 + HEAD)
            return
        y = top + index * height - self.scrolled
        right = self.menu.ctx.display.width() - MARGIN
        light(MARGIN, max(y, top), right, min(y + height, bottom))

    def wait(self, block, wait_duration):
        """Moves a long list with the finger until an entry is tapped, or
        with block False until nothing was touched for wait_duration. A
        list let go while it moves runs on and slows down."""
        ctx = self.menu.ctx
        wait_for_no_finger(ctx)
        start = last = None
        dragged = False
        base = speed = 0
        idle_since = time.ticks_ms()
        while True:
            ctx.input.wdt_feed_inc_entropy()
            point = finger(ctx)
            if point:
                if start is None:
                    start = point
                    # a touch that stops a moving list picks nothing
                    dragged = speed != 0
                    base = self.scrolled + point[1]
                    speed = 0
                elif not dragged and abs(point[1] - start[1]) >= SCROLL_SLACK:
                    dragged = True
                    base = self.scrolled + point[1]
                if dragged:
                    before = self.scrolled
                    self._scroll_to(base - point[1])
                    speed = (speed + self.scrolled - before) // 2
                last = point
            elif start is not None:
                start = None
                auto_shutdown.feed()
                idle_since = time.ticks_ms()
                index = None if dragged else self._touched(last)
                if index is not None:
                    self._light_entry(index)
                    ctx.input.touch.index = index
                    ctx.input.buttons_active = False
                    ctx.input.reset_ios_state()
                    return BUTTON_TOUCH
            elif speed:
                speed = speed * 9 // 10 if speed > 0 else -(-speed * 9 // 10)
                if not self._scroll_to(self.scrolled + speed):
                    speed = 0
                idle_since = time.ticks_ms()
            elif not block and time.ticks_ms() > idle_since + wait_duration:
                return None
            time.sleep_ms(10)

    def _rows(self, top, bottom, rows):
        """The card of rows. Returns where each row is."""
        if self.tiles:
            return self._tiles(top, bottom, rows)
        width = self.menu.ctx.display.width() - 2 * MARGIN
        subs = [self._sub(item[0]) for item in rows]
        # The rows share all the room there is, so a page ends at the bottom
        # edge. The last page of a long menu may hold fewer rows, which keep
        # the size they have on the pages before it.
        count = max(len(rows), self.rows_per_page)
        room_y = bottom - top
        big = room_y // count >= ROW_BIG
        font = lcd.FONT_TITLE if big else lcd.FONT_LABEL
        size = BIG_ICON if big else ICON
        # A menu of two or three entries keeps them at a normal size
        room_y = min(room_y, count * ROW_MAX)
        edges = [top + i * room_y // count for i in range(len(rows) + 1)]
        lcd.box(MARGIN, top, width, edges[-1] - top, RADIUS, CARD, EDGE)
        lead = size + 12 if any(ICONS.get(english(item[0])) for item in rows) else 0
        places = []
        for i, item in enumerate(rows):
            y = edges[i]
            height = edges[i + 1] - y
            if i:
                lcd.fill_rectangle(MARGIN + 1, y, width - 2, 1, LINE)
            self._row(y, height, item, subs[i], font, size, lead)
            places.append((MARGIN, y, MARGIN + width, y + height))
        return places

    def draw(self):
        """Draws the page of the menu now in view and sets its touch areas"""
        ctx = self.menu.ctx
        width = ctx.display.width()
        view = list(self.menu.menu_view)
        roles = self._roles(view)
        places = [None] * len(view)

        if self.offset is None:
            draw_top_bar(ctx)
        if self._has_head():
            self._head()
        elif self._is_opening():
            self._hero()

        if self.scrolls:
            self._draw_list()
            ctx.input.touch.clear_regions()
            return

        bottom = ctx.display.height() - MARGIN
        back_place = (0, TOP_BAR, MARGIN + HEAD + 12, TOP_BAR + 6 + HEAD + GAP)
        if self._back_below():
            bottom -= RED_BUTTON
            label = self.menu.menu[-1][0]
            if label.startswith("< "):
                label = label[2:]
            self._button(bottom, RED_BUTTON, (label, True), GHOST_ITEM, "chevron-left")
            back_place = (MARGIN, bottom, width - MARGIN, bottom + RED_BUTTON)
            bottom -= GAP
        for i in range(len(view) - 1, -1, -1):
            if roles[i] == RED_ITEM:
                bottom -= RED_BUTTON
                self._button(bottom, RED_BUTTON, view[i], RED_ITEM)
                places[i] = (MARGIN, bottom, width - MARGIN, bottom + RED_BUTTON)
                bottom -= GAP
        if bottom < ctx.display.height() - MARGIN:
            bottom -= GAP

        rows = [i for i in range(len(view)) if roles[i] == ROW_ITEM]
        buttons = len(view) - len(rows) - roles.count(RED_ITEM)
        first_y = self._first_y()
        button = self._button_height()
        y = first_y
        for i, item in enumerate(view):
            if roles[i] in (MAIN_ITEM, GHOST_ITEM):
                self._button(y, button, item, roles[i])
                places[i] = (MARGIN, y, width - MARGIN, y + button)
                y += button + GAP
        if buttons:
            y += GAP

        if rows:
            row_places = self._rows(y, bottom, [view[i] for i in rows])
            for i, place in zip(rows, row_places):
                places[i] = place

        lights = list(places)
        if self.has_back:
            # the way back answers as the entry after the last one in view
            places.append(back_place)
            if not self._back_below():
                back_place = (MARGIN, TOP_BAR + 6, MARGIN + HEAD, TOP_BAR + 6 + HEAD)
            lights.append(back_place)
        ctx.input.touch.set_rects(places, lights)
