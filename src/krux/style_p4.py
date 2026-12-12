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
import lcd
from krux.kboard import kboard
from krux.krux_settings import t, locale_control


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


BG = grey(3)
CARD = grey(4)
LINE = grey(6)
TEXT = grey(30)
DIM = grey(17)
LEAD = grey(20)
CHEVRON = grey(13)
OFF = grey(9)
MAIN_BG = grey(30)
MAIN_TEXT = grey(2)
RED_TEXT = rgb(0xE9706F)
RED_LINE = rgb(0x6A3030)
PILL_BG = rgb(0x3A2A10)
PILL_TEXT = rgb(0xF5B942)
BATTERY = grey(25)
CHARGE = rgb(0x34D399)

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
ROW_FILL = 72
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
        lcd.icon(x, middle - 6, "fingerprint-pattern", DIM, 13)
        lcd.text(
            x + 17, middle, ctx.wallet.key.fingerprint_hex_str(), TEXT, lcd.FONT_DATA
        )
    if kboard.has_battery and ctx.power_manager is not None:
        charge = ctx.power_manager.battery_charge_remaining()
        x = ctx.display.width() - MARGIN - 4 - 21
        lcd.box(x, middle - 6, 21, 11, 3, None, BATTERY)
        lcd.fill_rectangle(x + 22, middle - 2, 2, 3, BATTERY)
        lcd.fill_rectangle(
            x + 3, middle - 3, int(15 * min(max(charge, 0), 1)), 5, CHARGE
        )


class MenuLook:
    """Draws one Menu and tells the touch code where its items are"""

    def __init__(self, menu, has_back, title=None):
        self.menu = menu
        self.has_back = has_back
        if title is None and titles:
            title = titles[-1]
        self.title = title
        # The last entry of a menu with a way back is that way back. It is
        # drawn as the arrow in the heading, on every page of the menu.
        self.items = menu.menu[:-1] if has_back else menu.menu
        self.page_size = self._page_size()

    def _has_head(self):
        return self.has_back or self.title is not None

    def _first_y(self):
        """Where the items start, below the top bar and the heading"""
        if self._has_head():
            return TOP_BAR + 6 + HEAD + GAP
        if self.menu.ctx.wallet is None:
            return TOP_BAR + HERO
        return TOP_BAR + 12

    def _button_height(self):
        if not self._has_head() and self.menu.ctx.wallet is not None:
            return BIG_BUTTON
        return BUTTON

    def _sub(self, label):
        """The second line of a row, or None"""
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
        if reds:
            bottom -= reds * (RED_BUTTON + GAP) + GAP
        smallest = ROW_MIN
        if any(self._sub(item[0]) for item in self.items):
            smallest = ROW_SUB
        return buttons + reds + max((bottom - top) // smallest, 1)

    def _button(self, y, height, item, role):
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
        icon = ICONS.get(english(label))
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
        return not self._has_head() and self.menu.ctx.wallet is None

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

    def _rows(self, top, bottom, rows):
        """The card of rows. Returns where each row is."""
        width = self.menu.ctx.display.width() - 2 * MARGIN
        subs = [self._sub(item[0]) for item in rows]
        if any(subs):
            tallest = ROW_SUB
        elif self._is_opening() or self._has_head():
            tallest = ROW_TALL if len(rows) <= 4 else ROW
        else:
            # the menu of a loaded wallet fills its screen
            tallest = ROW_FILL
        height = max(min((bottom - top) // len(rows), tallest), 1)
        big = height >= 60 and not any(subs)
        font = lcd.FONT_TITLE if big else lcd.FONT_LABEL
        size = BIG_ICON if big else ICON
        lcd.box(MARGIN, top, width, height * len(rows), RADIUS, CARD, LINE)
        icons = [ICONS.get(english(item[0])) for item in rows]
        lead = size + 12 if any(icons) else 0
        places = []
        for i, (label, action) in enumerate(rows):
            y = top + i * height
            middle = y + height // 2
            if i:
                lcd.fill_rectangle(MARGIN + 1, y, width - 2, 1, LINE)
            x = MARGIN + 14
            if icons[i]:
                lcd.icon(x, middle - size // 2, icons[i], LEAD if action else OFF, size)
            room = width - 14 - lead - 14 - 14 - 8
            ink = TEXT if action else OFF
            if subs[i]:
                lcd.text(x + lead, middle - 9, fit(label, font, room), ink, font)
                lcd.text(
                    x + lead,
                    middle + 10,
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

        draw_top_bar(ctx)
        if self._has_head():
            self._head()
        elif self._is_opening():
            self._hero()

        bottom = ctx.display.height() - MARGIN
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
        if self._is_opening():
            # The opening menu fills the screen: what can be touched sits
            # at the bottom, under the thumb, and spare room goes above it
            need = buttons * (button + GAP) + (GAP if buttons else 0)
            need += len(rows) * (ROW_TALL if len(rows) <= 4 else ROW)
            y = max(y, bottom - need)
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
            # the arrow answers as the entry after the last one in view
            places.append((0, TOP_BAR, MARGIN + HEAD + 12, TOP_BAR + 6 + HEAD + GAP))
        ctx.input.touch.set_rects(places)
