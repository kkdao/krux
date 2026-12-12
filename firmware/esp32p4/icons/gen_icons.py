#!/usr/bin/env python3
"""Turns the icon drawings under vendor/ and own/ into the pixels the
board draws. The ones in own/ are drawn for this screen, where the ridges
of the usual fingerprint icon run together.

Writes out/krux_icons.c: every icon at each size the look uses, as one
byte of coverage per pixel, which the lcd module blends in the colour a
page asks for.

Run it with:
  uv run --no-project --with resvg-py --with pillow python gen_icons.py
"""
import io
import pathlib
import re

import resvg_py
from PIL import Image

HERE = pathlib.Path(__file__).resolve().parent
SIZES = (14, 17, 20, 22)
# The fingerprint is also shown large when a wallet is loaded.
LARGE = {"fingerprint": (72,)}
# The look draws the icons with a thinner line than their files carry.
STROKE = "1.75"


def coverage(svg, size):
    svg = re.sub(r'stroke-width="[^"]*"', 'stroke-width="%s"' % STROKE, svg, count=1)
    svg = svg.replace('stroke="currentColor"', 'stroke="#ffffff"')
    png = bytes(resvg_py.svg_to_bytes(svg_string=svg, width=size, height=size))
    image = Image.open(io.BytesIO(png)).convert("RGBA")
    assert image.size == (size, size), image.size
    return image.getchannel("A").tobytes()


def main():
    files = [*(HERE / "vendor").glob("*.svg"), *(HERE / "own").glob("*.svg")]
    files.sort(key=lambda path: path.stem)
    out = [
        "// Made by gen_icons.py from the drawings beside it. Not edited by hand.",
        '#include "krux_icons.h"',
        "",
    ]
    table = []
    for path in files:
        name, svg = path.stem, path.read_text()
        ident = name.replace("-", "_")
        for size in SIZES + LARGE.get(name, ()):
            data = coverage(svg, size)
            assert any(data), name
            out.append("static const uint8_t %s_%d[] = {" % (ident, size))
            for y in range(size):
                row = data[y * size:(y + 1) * size]
                out.append("    " + "".join("0x%02x," % b for b in row))
            out.append("};")
            table.append('    {"%s", %d, %s_%d},' % (name, size, ident, size))
    out.append("")
    out.append("const krux_icon_t krux_icons[] = {")
    out.extend(table)
    out.append("};")
    out.append("const size_t krux_icon_count = sizeof(krux_icons) / sizeof(krux_icons[0]);")
    (HERE / "out").mkdir(exist_ok=True)
    (HERE / "out" / "krux_icons.c").write_text("\n".join(out) + "\n")
    (HERE / "out" / "krux_icons.h").write_text(
        "// Made by gen_icons.py. Not edited by hand.\n"
        "#pragma once\n"
        "#include <stddef.h>\n"
        "#include <stdint.h>\n\n"
        "// One icon at one size: size by size bytes, each how much of that\n"
        "// pixel the icon covers.\n"
        "typedef struct {\n"
        "    const char *name;\n"
        "    uint8_t size;\n"
        "    const uint8_t *coverage;\n"
        "} krux_icon_t;\n\n"
        "extern const krux_icon_t krux_icons[];\n"
        "extern const size_t krux_icon_count;\n"
    )
    print("%d icons at %d sizes" % (len(files), len(SIZES)))


if __name__ == "__main__":
    main()
