#!/usr/bin/env python3
"""Draws the two digits of the screensaver's binary rain into out/krux_rain.c, at
the cell size of each screen width, 4 bits of coverage a pixel.

Run it with:
  uv run --no-project --with pillow python gen_rain.py
"""

import pathlib

from PIL import Image, ImageDraw, ImageFont

HERE = pathlib.Path(__file__).resolve().parent
CHARS = "01"
CELLS = (16, 24, 36)  # for screens 320, 480 and 720 pixels wide
SCALE = 8


def glyph(char, cell):
    """One character filling its cell but for a small margin"""
    font = ImageFont.truetype(
        str(HERE / "vendor" / "JetBrainsMono-Regular.ttf"), cell * SCALE
    )
    big = Image.new("L", (cell * SCALE * 2, cell * SCALE * 2))
    ImageDraw.Draw(big).text(
        (cell * SCALE // 2, cell * SCALE // 4),
        char,
        255,
        font,
        stroke_width=cell * SCALE // 60,
        stroke_fill=255,
    )
    big = big.crop(big.getbbox())
    # the same height for both, and no wider than three quarters of the cell
    high = cell * SCALE * 13 // 16
    wide = min(big.width * high // big.height, cell * SCALE * 12 // 16)
    big = big.resize((wide, high), Image.LANCZOS)
    whole = Image.new("L", (cell * SCALE, cell * SCALE))
    whole.paste(big, ((whole.width - wide) // 2, (whole.height - high) // 2))
    return whole.resize((cell, cell), Image.BOX)


def main():
    out = [
        "// Made by gen_rain.py. Not edited by hand.",
        '#include "krux_rain.h"',
        "",
    ]
    for cell in CELLS:
        out.append("#if KRUX_RAIN_CELL == %d" % cell)
        out.append(
            "const uint8_t krux_rain_glyphs[KRUX_RAIN_GLYPHS][%d] = {"
            % (cell * cell // 2)
        )
        for char in CHARS:
            data = [(value * 15 + 127) // 255 for value in glyph(char, cell).tobytes()]
            assert max(data) == 15, char
            out.append("    {  // %s" % char)
            for y in range(cell):
                row = data[y * cell : (y + 1) * cell]
                pairs = zip(row[::2], row[1::2])
                out.append(
                    "        " + "".join("0x%02x," % (a << 4 | b) for a, b in pairs)
                )
            out.append("    },")
        out.append("};")
        out.append("#endif")
    (HERE / "out" / "krux_rain.c").write_text("\n".join(out) + "\n")
    (HERE / "out" / "krux_rain.h").write_text(
        "// Made by gen_rain.py. Not edited by hand.\n"
        "#pragma once\n"
        "#include <stdint.h>\n\n"
        "// The side of one character of the rain, in pixels, set by the width of\n"
        "// the screen so that every screen has about 20 columns.\n"
        "#ifndef KRUX_RAIN_CELL\n"
        '#include "krux_board.h"\n'
        "#if KRUX_SCREEN_W >= 720\n"
        "#define KRUX_RAIN_CELL 36\n"
        "#elif KRUX_SCREEN_W >= 480\n"
        "#define KRUX_RAIN_CELL 24\n"
        "#else\n"
        "#define KRUX_RAIN_CELL 16\n"
        "#endif\n"
        "#endif\n\n"
        "#define KRUX_RAIN_GLYPHS %d\n\n"
        "// Two pixels a byte, the left one in the high half.\n"
        "extern const uint8_t\n"
        "    krux_rain_glyphs[KRUX_RAIN_GLYPHS][KRUX_RAIN_CELL * KRUX_RAIN_CELL / 2];\n"
        % len(CHARS)
    )
    print("%d characters at %d sizes" % (len(CHARS), len(CELLS)))


if __name__ == "__main__":
    main()
