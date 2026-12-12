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


# The look's colours for each of Krux's themes, in the order use_theme takes
# them. Yellow is kept for what asks for care, such as a test network.
PALETTES = {
    ThemeSettings.DARK_THEME_NAME: (
        grey(3),  # BG
        grey(4),  # CARD
        grey(6),  # LINE
        grey(30),  # TEXT
        grey(17),  # DIM
        grey(20),  # LEAD
        grey(13),  # CHEVRON
        grey(9),  # OFF
        grey(30),  # MAIN_BG
        grey(2),  # MAIN_TEXT
        rgb(0xE9706F),  # RED_TEXT
        rgb(0x6A3030),  # RED_LINE
        rgb(0x3A2A10),  # PILL_BG
        rgb(0xF5B942),  # PILL_TEXT
        0xBD0E,  # HIGHLIGHT, LIGHTBLUE in themes.py
        grey(25),  # BATTERY
        rgb(0x34D399),  # CHARGE
    ),
    # The background is plain white, which pages with QR codes look for
    ThemeSettings.LIGHT_THEME_NAME: (
        0xFFFF,
        rgb(0xEFEFEF),
        rgb(0xC6C6C6),
        grey(3),
        grey(12),
        grey(11),
        grey(16),
        grey(19),
        grey(4),
        grey(31),
        rgb(0xB3261E),
        rgb(0xE0A09C),
        rgb(0xFBE3B0),
        rgb(0x7A4A00),
        rgb(0x1A56C4),
        grey(8),
        rgb(0x12875A),
    ),
    ThemeSettings.ORANGE_THEME_NAME: (
        grey(2),
        rgb(0x2A1D0C),
        rgb(0x4A3314),
        rgb(0xFFA500),
        rgb(0xB97E24),
        rgb(0xD08C20),
        rgb(0x94651F),
        rgb(0x6B4A1A),
        rgb(0xFFA500),
        grey(2),
        rgb(0xFF6B66),
        rgb(0x7A3030),
        rgb(0x4A4406),
        rgb(0xFFF04A),
        rgb(0xFFF1DC),
        rgb(0xD08C20),
        rgb(0x34D399),
    ),
    ThemeSettings.GREEN_THEME_NAME: (
        grey(1),
        rgb(0x08200E),
        rgb(0x10401C),
        rgb(0x00FF00),
        rgb(0x22A83A),
        rgb(0x22C040),
        rgb(0x1C8030),
        rgb(0x185C26),
        rgb(0x00FF00),
        grey(1),
        rgb(0xFF6B66),
        rgb(0x7A3030),
        rgb(0x3A2A10),
        rgb(0xF5B942),
        rgb(0x00FFFF),
        rgb(0x22C040),
        rgb(0x00FF00),
    ),
    ThemeSettings.PINK_THEME_NAME: (
        grey(2),
        rgb(0x281428),
        rgb(0x4A2448),
        rgb(0xFF9CFF),
        rgb(0xB468B0),
        rgb(0xD070CC),
        rgb(0x8E4E8A),
        rgb(0x68386A),
        rgb(0xFF9CFF),
        grey(2),
        rgb(0xFF6B66),
        rgb(0x7A3030),
        rgb(0x3A2A10),
        rgb(0xF5B942),
        rgb(0xFF50FF),
        rgb(0xD070CC),
        rgb(0x34D399),
    ),
}

(
    BG,
    CARD,
    LINE,
    TEXT,
    DIM,
    LEAD,
    CHEVRON,
    OFF,
    MAIN_BG,
    MAIN_TEXT,
    RED_TEXT,
    RED_LINE,
    PILL_BG,
    PILL_TEXT,
    HIGHLIGHT,
    BATTERY,
    CHARGE,
) = PALETTES[ThemeSettings.DARK_THEME_NAME]


def use_theme(name):
    """Takes the colours of one of Krux's themes"""
    # pylint: disable=W0603
    global BG, CARD, LINE, TEXT, DIM, LEAD, CHEVRON, OFF, MAIN_BG, MAIN_TEXT
    global RED_TEXT, RED_LINE, PILL_BG, PILL_TEXT, HIGHLIGHT, BATTERY, CHARGE
    (
        BG,
        CARD,
        LINE,
        TEXT,
        DIM,
        LEAD,
        CHEVRON,
        OFF,
        MAIN_BG,
        MAIN_TEXT,
        RED_TEXT,
        RED_LINE,
        PILL_BG,
        PILL_TEXT,
        HIGHLIGHT,
        BATTERY,
        CHARGE,
    ) = PALETTES[name]


MARGIN = 16
TOP_BAR = 28
HEAD = 36
HERO = 78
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
ROW_MAX = 88
TILE_MIN = 56
BIG_ICON = 22
RADIUS = 9
ICON = 17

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
    "Flash Tools": "memory-stick",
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
        x = ctx.display.width() - MARGIN - 4 - 21
        lcd.box(x, middle - 6, 21, 11, 3, None, BATTERY)
        lcd.fill_rectangle(x + 22, middle - 2, 2, 3, BATTERY)
        lcd.fill_rectangle(
            x + 3, middle - 3, int(15 * min(max(charge, 0), 1)), 5, CHARGE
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
    lcd.box(MARGIN, top, ctx.display.width() - 2 * MARGIN, height, RADIUS, CARD, LINE)
    width = ctx.display.width()
    y = top + 7 + 11
    size = lcd.text_width(fingerprint, lcd.FONT_DATA) + FINGERPRINT_LEAD
    draw_fingerprint((width - size) // 2, y, fingerprint)
    for line in lines:
        y += 23
        font = lcd.FONT_LABEL
        if "m/" in line:
            # the arrow Krux puts before a path is not in this font
            line = line[line.find("m/") :]
            font = lcd.FONT_DATA
        line = fit(line, font, width - 4 * MARGIN)
        # a test network stands out, as in the top bar
        ink = PILL_TEXT if line in ("Testnet", "Regtest", "Signet") else TEXT
        lcd.text((width - lcd.text_width(line, font)) // 2, y, line, ink, font)
    return top + height


def pair_buttons(ctx, left, right):
    """Two buttons side by side at the bottom of the screen, the right one
    the main one. Returns where they start."""
    width = ctx.display.width()
    y = ctx.display.height() - MARGIN - BUTTON
    half = (width - 2 * MARGIN - GAP) // 2
    lcd.box(MARGIN, y, half, BUTTON, RADIUS, CARD, LINE)
    left = fit(left, lcd.FONT_LABEL, half - 16)
    lcd.text(
        MARGIN + (half - lcd.text_width(left, lcd.FONT_LABEL)) // 2,
        y + BUTTON // 2,
        left,
        TEXT,
        lcd.FONT_LABEL,
    )
    x = width - MARGIN - half
    lcd.box(x, y, half, BUTTON, RADIUS, MAIN_BG)
    right = fit(right, lcd.FONT_LABEL, half - 16)
    lcd.text(
        x + (half - lcd.text_width(right, lcd.FONT_LABEL)) // 2,
        y + BUTTON // 2,
        right,
        MAIN_TEXT,
        lcd.FONT_LABEL,
    )
    return y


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
    ctx.input.touch.set_rects(areas)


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
    return ctx.input.touch.current_index()


def prompt(ctx, text, offset_y=0, highlight_prefix=""):
    """Asks Yes or No: the question where Krux puts it, the two answers as
    buttons at the bottom. Returns True for Yes."""
    from krux.input import BUTTON_TOUCH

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
            lcd.box(MARGIN, y, width - 2 * MARGIN, slot, RADIUS, CARD, LINE)
            lcd.icon(
                width - MARGIN - 14 - ICON, y + (slot - ICON) // 2, "check", HIGHLIGHT
            )
        if not 0 <= i < len(names):
            continue
        font = lcd.FONT_BIG if picked else lcd.FONT_TITLE
        near = abs(i - index) < 2
        ink = TEXT if picked else (DIM if near else OFF)
        name = fit(names[i], font, width - 2 * MARGIN - 80)
        x = (width - lcd.text_width(name, font)) // 2
        lcd.text(x, y + slot // 2, name, ink, font)


def pick(ctx, title, names, index):
    """A wheel of names to swipe through. It moves with the finger, a tap
    on a name brings it to the middle. Returns the index picked, or None
    when left with the back arrow."""
    width, screen = ctx.display.width(), ctx.display.height()
    head = TOP_BAR + 6
    ctx.display.clear()
    lcd.box(MARGIN - 4, head, HEAD, HEAD, RADIUS, CARD, LINE)
    inset = (HEAD - ICON) // 2
    lcd.icon(MARGIN - 4 + inset, head + inset, "chevron-left", TEXT)
    title = fit(title, lcd.FONT_TITLE, width - 2 * MARGIN - HEAD - 10)
    lcd.text(MARGIN + HEAD + 6, head + HEAD // 2, title, TEXT, lcd.FONT_TITLE)
    go_y = screen - MARGIN - BUTTON
    lcd.box(MARGIN, go_y, width - 2 * MARGIN, BUTTON, RADIUS, MAIN_BG)
    go_text = t("Go")
    x = (width - lcd.text_width(go_text, lcd.FONT_TITLE)) // 2
    lcd.text(x, go_y + BUTTON // 2, go_text, MAIN_TEXT, lcd.FONT_TITLE)

    top = head + HEAD + GAP
    height = go_y - GAP - top
    slot = height // WHEEL_SLOTS
    touch = ctx.input.touch
    touch.clear_regions()
    flipped = Settings().is_flipped_orientation()

    def finger():
        point = touch.touch_driver.current_point()
        if isinstance(point, tuple):
            if flipped:
                return (width - point[0], screen - point[1])
            return point
        return None

    # the finger that opened this page may still be down
    while finger():
        ctx.input.wdt_feed_inc_entropy()
        time.sleep_ms(10)
    _draw_wheel(ctx, names, index, top, height)
    start, last = None, (0, 0)
    base = index
    dragged = False
    result = None
    while True:
        ctx.input.wdt_feed_inc_entropy()
        point = finger()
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
    lcd.box(MARGIN, 30, room, 44, RADIUS, CARD, LINE)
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
        fill, line, ink, font = MAIN_BG, None, MAIN_TEXT, lcd.FONT_LABEL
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
    lcd.box(MARGIN, top, width - 2 * MARGIN, bottom - top, RADIUS, CARD, LINE)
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
            DIM,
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
        # what a setting is set to now, by label, drawn under the label
        self.values = {}
        self.page_size = self._page_size()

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
        if self.menu.ctx.wallet is None:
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
        # how many rows a full page holds: a page with fewer keeps their size
        self.rows_per_page = min(max(fit_rows, 1), rows)
        return buttons + reds + self.rows_per_page

    def _button(self, y, height, item, role, icon=None):
        """One button across the screen, its icon and label in the middle"""
        label, action = item
        width = self.menu.ctx.display.width() - 2 * MARGIN
        if role == MAIN_ITEM:
            fill, line, ink = MAIN_BG, None, MAIN_TEXT
        elif role == RED_ITEM:
            fill, line, ink = None, RED_LINE, RED_TEXT
        else:
            fill, line, ink = CARD, LINE, TEXT
        if action is None:
            fill, line, ink = None, LINE, OFF
        lcd.box(MARGIN, y, width, height, RADIUS, fill, line)
        icon = icon or ICONS.get(english(label))
        font = lcd.FONT_TITLE if height == BIG_BUTTON else lcd.FONT_LABEL
        label = fit(label, font, width - 3 * MARGIN)
        content = lcd.text_width(label, font) + (ICON + GAP if icon else 0)
        x = MARGIN + (width - content) // 2
        middle = y + height // 2
        if icon:
            lcd.icon(x, middle - ICON // 2, icon, ink)
            x += ICON + GAP
        lcd.text(x, middle, label, ink, font)

    def _head(self):
        """The heading: the back arrow, the title, and the page number of a
        menu that has more than one page"""
        y = TOP_BAR + 6
        x = MARGIN
        width = self.menu.ctx.display.width()
        if self.has_back:
            x = MARGIN - 4
            lcd.box(x, y, HEAD, HEAD, RADIUS, CARD, LINE)
            lcd.icon(
                x + (HEAD - ICON) // 2, y + (HEAD - ICON) // 2, "chevron-left", TEXT
            )
            x += HEAD + 10
        right = width - MARGIN
        if len(self.items) > self.page_size:
            view = self.menu.menu_view
            pages = (len(self.items) + self.page_size - 1) // self.page_size
            tag = "%d / %d" % (view.offset // self.page_size + 1, pages)
            tag_width = lcd.text_width(tag, lcd.FONT_SMALL) + 14
            right -= tag_width
            lcd.box(right, y + 8, tag_width, 20, 6, None, LINE)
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
        """The opening screen's name, where other menus have a heading"""
        lcd.text(MARGIN, TOP_BAR + 10 + 16, "Krux", TEXT, lcd.FONT_HERO)
        line = translated(HERO_LINE)
        if not line:
            return
        width = self.menu.ctx.display.width() - 2 * MARGIN
        lcd.text(
            MARGIN, TOP_BAR + 10 + 45, fit(line, lcd.FONT_SUB, width), DIM, lcd.FONT_SUB
        )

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
            lcd.box(x, y, width, height, RADIUS, CARD if action else None, LINE)
            ink = TEXT if action else OFF
            font = lcd.FONT_TITLE
            if lcd.text_width(label, font) > width - 24:
                font = lcd.FONT_LABEL
            label = fit(label, font, width - 24)
            if any(icons):
                block = y + (height - BIG_ICON - 8 - 12) // 2
                if icons[i]:
                    lcd.icon(x + 12, block, icons[i], LEAD if action else OFF, BIG_ICON)
                lcd.text(x + 12, block + BIG_ICON + 8 + 6, label, ink, font)
                if action:
                    lcd.icon(
                        x + width - 12 - 14, block + 4, "chevron-right", CHEVRON, 14
                    )
            else:
                lcd.text(x + 12, y + height // 2, label, ink, font)
            places.append((x, y, x + width, y + height))
        return places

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
        lcd.box(MARGIN, top, width, edges[-1] - top, RADIUS, CARD, LINE)
        icons = [ICONS.get(english(item[0])) for item in rows]
        lead = size + 12 if any(icons) else 0
        places = []
        for i, (label, action) in enumerate(rows):
            y = edges[i]
            height = edges[i + 1] - y
            middle = y + height // 2
            if i:
                lcd.fill_rectangle(MARGIN + 1, y, width - 2, 1, LINE)
            x = MARGIN + 14
            if icons[i]:
                lcd.icon(x, middle - size // 2, icons[i], LEAD if action else OFF, size)
            room = width - 14 - lead - 14 - 14 - 8
            ink = TEXT if action else OFF
            if subs[i]:
                lcd.text(x + lead, middle - 10, fit(label, font, room), ink, font)
                lcd.text(
                    x + lead,
                    middle + 11,
                    fit(subs[i], lcd.FONT_SUB, room),
                    DIM if action else OFF,
                    lcd.FONT_SUB,
                )
            else:
                lcd.text(x + lead, middle, fit(label, font, room), ink, font)
            if action:
                lcd.icon(
                    MARGIN + width - 14 - 14, middle - 7, "chevron-right", CHEVRON, 14
                )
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

        if self.has_back:
            # the way back answers as the entry after the last one in view
            places.append(back_place)
        ctx.input.touch.set_rects(places)
