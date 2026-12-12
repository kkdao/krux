# Runs on the board. The picture object, its statistics, the QR reader and
# lcd.display(), on pictures made here, so nothing has to be in front of
# the camera.
import gc
import time

import image
import lcd
import qrcode

W, H = 320, 240


def check(name, ok, detail=""):
    if not ok:
        raise AssertionError("%s %s" % (name, detail))
    print("ok", name, detail)


def qr_picture(data, dark=0x0000, light=0xFFFF):
    """The code, drawn as large as fits, as RGB565 bytes"""
    code = qrcode.encode(data)
    size = 1
    while size * size < len(code) * 8 - 7:
        size += 1
    while size * size > len(code) * 8:
        size -= 1
    scale = (H - 16) // size
    left, top = (W - size * scale) // 2, (H - size * scale) // 2
    px = bytearray(light.to_bytes(2, "little") * (W * H))
    ink = dark.to_bytes(2, "little") * scale
    for y in range(size):
        for x in range(size):
            bit = y * size + x
            if code[bit // 8] >> (bit % 8) & 1:
                for row in range(scale):
                    at = 2 * ((top + y * scale + row) * W + left + x * scale)
                    px[at : at + len(ink)] = ink
    return image.from_rgb565(W, H, px)


# ---- the picture ----
half = b"\x00\x00" * (W // 2) + b"\xff\xff" * (W // 2)
img = image.from_rgb565(W, H, half * H)
check("size", (img.width(), img.height()) == (W, H))
check("bytes", img.to_bytes() == half * H)

# half black, half white: L is 0 or 102 in MaixPy's table, so its spread is 51
stats = img.get_statistics()
check("l_stdev", stats.l_stdev() in (50, 51), stats.l_stdev())
check("a_stdev", stats.a_stdev() <= 1, stats.a_stdev())
check("b_stdev", stats.b_stdev() <= 1, stats.b_stdev())

# half red, half green: the spread is in A
red_green = b"\x00\xf8" * (W // 2) + b"\xe0\x07" * (W // 2)
stats = image.from_rgb565(W, H, red_green * H).get_statistics()
print("red and green", stats.l_stdev(), stats.a_stdev(), stats.b_stdev())
check("colours are told apart", stats.a_stdev() > 70)
flat = image.from_rgb565(W, H, b"\x21\x08" * (W * H)).get_statistics()
check("flat", (flat.l_stdev(), flat.a_stdev(), flat.b_stdev()) == (0, 0, 0))

# ---- the QR reader ----
WORDS = "abandon " * 11 + "about"
found = qr_picture(WORDS).find_qrcodes()
check("text code found", len(found) == 1, len(found))
check(
    "text payload",
    bytes(found[0].payload()) == WORDS.encode(),
    type(found[0].payload()),
)

DIGITS = "0000" * 11 + "0003"
found = qr_picture(DIGITS).find_qrcodes()
check("digits are a str", found[0].payload() == DIGITS)

SEED = bytes([0, 255, 128, 10, 13, 0, 200, 195, 40, 7, 8, 9, 254, 1, 2, 0])
found = qr_picture(SEED).find_qrcodes()
check("binary payload", found[0].payload() == SEED, found[0].payload())

inverted = qr_picture(DIGITS, dark=0xFFFF, light=0x0000)
found = inverted.find_qrcodes(find_inverted=True)
check("light on dark", len(found) == 1 and found[0].payload() == DIGITS)
check("nothing in a plain picture", img.find_qrcodes() == [])

picture = qr_picture(WORDS)
lcd.stack_mark()
start = time.ticks_us()
for _ in range(20):
    picture.find_qrcodes()
took = time.ticks_diff(time.ticks_us(), start) // 20
print("one read takes", took, "us, main stack never used", lcd.stack_free())

# ---- lcd.display() ----
lcd.init()
lcd.clear(0)
# the first row red, the first column blue, where they meet red
px = bytearray(b"\xff\xff" * (W * H))
for y in range(H):
    px[2 * y * W : 2 * y * W + 2] = b"\x1f\x00"
px[: 2 * W] = b"\x00\xf8" * W
marked = image.from_rgb565(W, H, px)

lcd.rotation(2)
lcd.display(marked, oft=(16, 40), roi=(0, 0, 320, 240))
lcd.rotation(1)
check("on the side, first pixel", lcd.get_pixel(279, 16) == lcd.RED)
check("on the side, the first row runs down", lcd.get_pixel(279, 335) == lcd.RED)
check("on the side, the first column runs left", lcd.get_pixel(40, 16) == 0x1F00)
probe = lcd.get_pixel
check("nothing left of it", probe(39, 100) == 0)
check("nothing above it", probe(100, 15) == 0)
check("nothing below it", probe(100, 336) == 0)
# cut off at every edge, and off the screen altogether
for rotation in range(4):
    lcd.rotation(rotation)
    for oft in ((-100, -100), (400, 300), (-400, 0), (0, 900)):
        lcd.display(marked, oft=oft)
    lcd.display(marked)
lcd.rotation(1)
lcd.clear(0)
gc.collect()

print("PASS")
