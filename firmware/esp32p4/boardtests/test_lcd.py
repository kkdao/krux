# Runs on the board. Calls every lcd name Krux uses and checks what can be
# checked without eyes on the glass: what landed on the canvas, that the
# changed pixels were sent to the panel, and how much stack a draw needs.
#
# Colours are Krux's own, RGB565 with the two bytes swapped.
#
# What it leaves on the screen: lines of text in Krux's cell font, a
# rounded button, a circle and a QR code.
import time

import lcd
import qrcode

BLACK = 0x0000
WHITE = 0xFFFF
RED = 0x00F8
GREEN = 0xE007
ORANGE = 0x20FD
GREY = 0x14A5
INFO = 0x0842


def check(name, ok, detail=""):
    if not ok:
        raise AssertionError("%s %s" % (name, detail))
    print("ok", name, detail)


def px(x, y):
    return lcd.get_pixel(x, y)


# every name Krux reads from the module
for name in (
    "init clear width height rotation mirror bgr_to_rgb register draw_string "
    "string_width_px string_has_wide_glyph fill_rectangle draw_line draw_outline "
    "draw_circle draw_qr_code_binary BLACK WHITE RED YELLOW ORANGE MAGENTA"
).split():
    check("has " + name, hasattr(lcd, name))

# the ways Krux calls init
lcd.init()
lcd.init(invert=False)
lcd.init(invert=True, lcd_type=1)
lcd.init(type=3)
check("mirror", lcd.mirror(True) == 1 and lcd.mirror(False) == 0)
lcd.bgr_to_rgb(False)
lcd.register(0x3A, 0x05)
lcd.register(0xB2, [0x05, 0x05, 0x00, 0x33, 0x33])
check("colour names", (lcd.BLACK, lcd.WHITE, lcd.RED) == (BLACK, WHITE, RED))

# upright is 320 by 480, on its side the two swap, as Krux's display.py
# expects of rotation 1 and 2
check("rotation after init", lcd.rotation() == 1)
check("size upright", (lcd.width(), lcd.height()) == (320, 480))
check("rotation 2", lcd.rotation(2) == 2)
check("size on its side", (lcd.width(), lcd.height()) == (480, 320))
lcd.rotation(3)
check("size upside down", (lcd.width(), lcd.height()) == (320, 480))
lcd.rotation(1)
try:
    lcd.rotation(4)
    bad = False
except ValueError:
    bad = True
check("rotation 4 refused", bad)

lcd.clear(BLACK)
check("clear", lcd.count_not(0, 0, 320, 480, BLACK) == 0)
lcd.clear(GREY)
check("clear to a colour", lcd.count_not(0, 0, 320, 480, GREY) == 0 and px(319, 479) == GREY)
lcd.clear()
check("clear with no colour is black", lcd.count_not(0, 0, 320, 480, BLACK) == 0)

free_before = lcd.stack_mark()

# fill_rectangle covers exactly w by h
lcd.fill_rectangle(10, 10, 30, 20, RED)
check("rectangle inside", lcd.count_not(10, 10, 30, 20, RED) == 0)
check("rectangle outside", lcd.count_not(0, 0, 320, 480, BLACK) == 30 * 20)
lcd.fill_rectangle(300, 470, 50, 50, GREEN)  # runs off the screen
check("rectangle cut at the edge", px(319, 479) == GREEN and px(299, 479) == BLACK)
lcd.fill_rectangle(-5, 100, 10, 4, GREEN)
check("rectangle cut at the left", px(0, 100) == GREEN and px(4, 103) == GREEN and px(5, 100) == BLACK)
lcd.clear(BLACK)

# a rounded one: the corner is left out, the middle is full, and LVGL
# smooths the edge with colours in between
lcd.fill_rectangle(40, 60, 240, 48, INFO, 12)
check("rounded corner left out", px(40, 60) == BLACK and px(279, 107) == BLACK)
check("rounded middle", px(160, 84) == INFO and px(40, 84) == INFO and px(160, 60) == INFO)
between = 0
for y in range(60, 72):
    for x in range(40, 52):
        between += px(x, y) not in (BLACK, INFO)
check("rounded edge is smooth", between > 4, "%d pixels in between" % between)
check("rounded stays inside", lcd.count_not(0, 0, 320, 60, BLACK) == 0 and lcd.count_not(0, 108, 320, 372, BLACK) == 0)
lcd.clear(BLACK)

# a level or upright line stops one pixel short of its end, as on MaixPy
lcd.draw_line(20, 30, 120, 30, WHITE)
check("level line", lcd.count_not(0, 0, 320, 480, BLACK) == 100 and px(20, 30) == WHITE and px(119, 30) == WHITE and px(120, 30) == BLACK)
lcd.draw_line(20, 40, 20, 90, WHITE)
check("upright line", px(20, 40) == WHITE and px(20, 89) == WHITE and px(20, 90) == BLACK)
lcd.draw_line(200, 200, 230, 215, WHITE)
check("slanted line", px(200, 200) == WHITE and px(230, 215) == WHITE)
lcd.draw_line(50, 50, 50, 50, WHITE)
check("a line with no length draws nothing", px(50, 50) == BLACK)
lcd.clear(BLACK)

# an outline is w + 1 by h + 1 and empty inside
lcd.draw_outline(100, 100, 40, 20, ORANGE)
check("outline corners", all(px(x, y) == ORANGE for x, y in ((100, 100), (140, 100), (100, 120), (140, 120))))
check("outline is empty inside", lcd.count_not(101, 101, 39, 19, BLACK) == 0)
check("outline pixel count", lcd.count_not(0, 0, 320, 480, BLACK) == 2 * 41 + 2 * 19)
lcd.clear(BLACK)

# a filled circle, and one quarter of one
lcd.draw_circle(160, 240, 20, 0, WHITE)
check("circle middle and rim", px(160, 240) == WHITE and px(160, 221) == WHITE and px(141, 240) == WHITE)
check("circle leaves its box corners", px(141, 221) == BLACK and px(180, 260) == BLACK)
check("circle stays in its box", lcd.count_not(0, 0, 320, 480, BLACK) == lcd.count_not(140, 220, 41, 41, BLACK))
lcd.clear(BLACK)
lcd.draw_circle(160, 240, 20, 1, WHITE)  # top right
check("quarter circle", px(170, 230) == WHITE and px(150, 230) == BLACK and px(170, 250) == BLACK)
lcd.clear(BLACK)

# text: 12 by 24 cells, 24 wide for what MaixPy calls wide
check("width of nothing", lcd.string_width_px("") == 0)
check("width", lcd.string_width_px("Load Mnemonic") == 13 * 12)
check("width with accents", lcd.string_width_px("Mnemônico …") == 11 * 12)
check("width of a thin space", lcd.string_width_px(" ") == 12)
check("width of wide glyphs", lcd.string_width_px("助记词") == 3 * 24)
check("width mixed", lcd.string_width_px("a助b") == 12 + 24 + 12)
check("has a wide glyph", lcd.string_has_wide_glyph("a助b") == 1)
check("has no wide glyph", lcd.string_has_wide_glyph("Mnemônico") == 0)

# draw_string paints its cells' background, then the glyphs, and touches
# nothing outside the cells
lcd.clear(BLACK)
lcd.draw_string(24, 48, "Mg", WHITE, INFO)
check("text background", px(24, 48) == INFO and px(47, 71) == INFO)
check("text only in its cells", lcd.count_not(0, 0, 320, 480, BLACK) == lcd.count_not(24, 48, 24, 24, BLACK))
white = 24 * 24 - lcd.count_not(24, 48, 24, 24, WHITE)
smooth = lcd.count_not(24, 48, 24, 24, INFO) - white
check("text glyph pixels", white > 30, "%d white" % white)
check("text is smooth", smooth > 10, "%d pixels in between" % smooth)
check("first cell has ink", lcd.count_not(24, 48, 12, 24, INFO) > 20)
check("second cell has ink", lcd.count_not(36, 48, 12, 24, INFO) > 20)

# a full block fills its cell, which is how the splash logo is drawn
lcd.clear(BLACK)
lcd.draw_string(0, 0, "█ █", WHITE, BLACK)
check("full block", lcd.count_not(0, 0, 12, 24, WHITE) == 0)
check("thin space is an empty cell", lcd.count_not(12, 0, 12, 24, BLACK) == 0)
check("second full block", lcd.count_not(24, 0, 12, 24, WHITE) == 0)

# 26 cells is the whole width, and text running past the edge is cut
lcd.clear(BLACK)
lcd.draw_string(4, 100, "W" * 26, WHITE, BLACK)
check("26 cells", lcd.count_not(4 + 25 * 12, 100, 12, 24, BLACK) > 20)
lcd.draw_string(300, 200, "WWWW", WHITE, BLACK)
check("text past the edge", lcd.count_not(300, 200, 20, 24, BLACK) > 20)
lcd.draw_string(10, 300, "", WHITE, RED)
check("empty text draws nothing", lcd.count_not(0, 290, 320, 50, BLACK) == 0)
# the defaults are MaixPy's, red on black
lcd.draw_string(10, 330, "M")
check("default colours", px(10, 330) == BLACK and lcd.count_not(10, 330, 12, 24, RED) < 12 * 24)

free_least = lcd.stack_free()

# QR: 21 modules in 200 pixels is 8 pixels a module with a 16 pixel rim
lcd.clear(BLACK)
code = qrcode.encode("krux")
lcd.draw_qr_code_binary(60, 140, code, 200, BLACK, WHITE, WHITE)
check("QR rim", lcd.count_not(60, 140, 200, 16, WHITE) == 0 and lcd.count_not(60, 140, 16, 200, WHITE) == 0)
check("QR finder corner is dark", lcd.count_not(76, 156, 56, 8, BLACK) == 0)
check("QR finder inside is light", lcd.count_not(84, 164, 40, 8, WHITE) == 0)
check("QR finder middle is dark", lcd.count_not(92, 172, 24, 24, BLACK) == 0)
check("QR after the finder is light", lcd.count_not(132, 156, 8, 56, WHITE) == 0)
check("QR stays in its square", lcd.count_not(0, 0, 320, 480, BLACK) == lcd.count_not(60, 140, 200, 200, BLACK))
lcd.draw_qr_code_binary(60, 140, b"", 200)  # an empty code draws nothing
lcd.draw_qr_code_binary(200, 400, code, 200, BLACK, WHITE, WHITE)  # runs off the screen

# what is left on the glass
lcd.clear(BLACK)
lcd.draw_string(10, 5, "Krux on ESP32-P4", ORANGE, BLACK)
lcd.draw_line(0, 34, 320, 34, GREY)
for i, label in enumerate(("Load Mnemonic", "New Mnemonic", "Settings", "Tools", "About")):
    lcd.draw_string((320 - lcd.string_width_px(label)) // 2, 60 + i * 48, label, WHITE, BLACK)
lcd.fill_rectangle(40, 310, 240, 48, INFO, 12)
lcd.draw_string((320 - 12 * 8) // 2, 322, "Shutdown", RED, INFO)
lcd.draw_circle(40, 420, 12, 0, GREEN)
lcd.draw_qr_code_binary(200, 370, code, 100, BLACK, WHITE, WHITE)

before = lcd.flush_count()
time.sleep_ms(300)
sent = lcd.flush_count()
check("sent to the panel", sent > 0, "%d flushes" % sent)
time.sleep_ms(300)
check("nothing more sent while idle", lcd.flush_count() == sent)

print("stack free at the first draw", free_before, "least free", free_least, "draws needed", free_before - free_least)
check("stack left over", free_least > 4096, "%d bytes" % free_least)

print("PASS")
