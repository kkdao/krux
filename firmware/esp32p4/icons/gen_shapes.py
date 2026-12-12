#!/usr/bin/env python3
"""Draws the two shapes that bits gather into: the fingerprint when a wallet
is loaded, and the tick when something was signed.

Writes out/krux_shapes_<width>.c for each width a screen can have. For each pixel it holds how much of it the shape
covers and at what moment, 0 to 255, the shape gets there, and then the
points the bits fly to, in the order they arrive.

Run it with:
  uv run --no-project --with numpy python gen_shapes.py
"""

import math
import pathlib

import numpy as np

HERE = pathlib.Path(__file__).resolve().parent

RIDGES = 8
PITCH = 5.6  # from one ridge to the next, on a drawing 100 wide
MIDDLE = (50.5, 45.0)  # what the ridges curl around
OVAL = (50.0, 49.5, 45.0, 47.0)  # where the finger ends
# Where a ridge breaks off for a moment, as parts of its length
BREAKS = {2: (0.79, 0.84), 4: (0.2, 0.24), 5: (0.66, 0.69), 7: (0.36, 0.39)}


def inside(x, y):
    cx, cy, a, b = OVAL
    return ((x - cx) / a) ** 2 + ((y - cy) / b) ** 2 <= 1


def ridge(i):
    """The points of one ridge, from its left end over the top to its right"""
    radius = PITCH * i
    cx, cy = MIDDLE

    def leg(side):
        points = []
        for step in range(0, 700):
            down = step / 10
            # the legs open a little and lean over, as on a real finger
            x = cx + side * radius * (1 + down * 0.0035) - 0.0042 * down * down
            y = cy + down
            if not inside(x, y):
                break
            points.append((x, y))
        return points

    if i == 0:  # the middle is one line
        return np.array(leg(1))
    top = [
        (cx - radius * math.cos(a), cy - 1.08 * radius * math.sin(a))
        for a in np.linspace(0, math.pi, 40 + 40 * i)
    ]
    top = [p for p in top if inside(*p)]
    return np.array(leg(-1)[::-1] + top + leg(1))


def length_along(points):
    steps = np.hypot(*np.diff(points, axis=0).T)
    along = np.concatenate([[0], np.cumsum(steps)])
    return along / along[-1]


def fingerprint():
    """Lines as (points, the moment each point is reached, 0 to 1)"""
    for i in range(RIDGES):
        points = ridge(i)
        along = length_along(points)
        if i in BREAKS:
            start, end = BREAKS[i]
            kept = (along < start) | (along > end)
            points, along = points[kept], along[kept]
        if i % 2:
            along = 1 - along
        # from the middle outwards, each while the one before still runs
        yield points, 0.42 * i / (RIDGES - 1) + 0.58 * along


def tick():
    angles = np.linspace(0, 2 * math.pi, 600)
    ring = np.array([(50 + 45 * math.sin(a), 50 - 45 * math.cos(a)) for a in angles])
    yield ring, 0.62 * np.linspace(0, 1, len(ring))
    corners = [(29.5, 51.5), (43.5, 65.5), (71.0, 36.5)]
    line = np.concatenate(
        [
            np.linspace(corners[0], corners[1], 200),
            np.linspace(corners[1], corners[2], 400),
        ]
    )
    yield line, 0.5 + 0.5 * length_along(line)


WIDTHS = (320, 480)

# name, how wide it is drawn on a screen 320 wide, the width of its lines on a drawing 100 wide,
# and how many bits fly into it
SHAPES = (
    ("fingerprint", fingerprint, 132, 2.7, 260),
    ("signed", tick, 88, 6.0, 150),
)


def pixels(lines, size, line_width):
    grid = (np.arange(size) + 0.5) * 100 / size
    px, py = np.meshgrid(grid, grid)
    near = np.full((size, size), 1e9)
    when = np.zeros((size, size))
    for points, moments in lines:
        for (x, y), moment in zip(points, moments):
            far = np.hypot(px - x, py - y)
            closer = far < near
            near[closer] = far[closer]
            when[closer] = moment
    cover = np.clip((line_width / 2 - near) * size / 100 + 0.5, 0, 1)
    cover = np.rint(cover * 255).astype(int)
    when = np.rint(when * 255).astype(int)
    when[cover == 0] = 0
    return cover, when


def landings(cover, when, count):
    """count pixels spread evenly over the shape, by when they are reached"""
    ys, xs = np.nonzero(cover > 200)
    order = np.lexsort((xs, ys, when[ys, xs]))
    picked = order[np.linspace(0, len(order) - 1, count).astype(int)]
    return [(xs[i], ys[i], when[ys[i], xs[i]]) for i in picked]


def write(width):
    out = ["// Made by gen_shapes.py. Not edited by hand.", '#include "krux_shapes.h"']
    table = []
    for name, lines, size, line_width, count in SHAPES:
        size = size * width // 320
        assert size < 256, name
        cover, when = pixels(lines(), size, line_width)
        for part, data in (("cover", cover), ("when", when)):
            out += ["", "static const uint8_t %s_%s[] = {" % (name, part)]
            out += ["    " + "".join("%d," % v for v in row) for row in data]
            out.append("};")
        out += ["", "static const uint8_t %s_bits[][3] = {" % name]
        out += ["    {%d, %d, %d}," % point for point in landings(cover, when, count)]
        out.append("};")
        table.append(
            '    {"%s", %d, %d, %s_cover, %s_when, %s_bits},'
            % (name, size, count, name, name, name)
        )
    out += ["", "const krux_shape_t krux_shapes[] = {", *table, "};"]
    (HERE / "out" / ("krux_shapes_%d.c" % width)).write_text("\n".join(out) + "\n")


def main():
    for width in WIDTHS:
        write(width)
    (HERE / "out" / "krux_shapes.h").write_text(
        "// Made by gen_shapes.py. Not edited by hand.\n"
        "#pragma once\n"
        "#include <stdint.h>\n\n"
        "// A shape, size by size pixels: how much of each it covers, the\n"
        "// moment it gets there, and where its bits land, as x, y, moment.\n"
        "typedef struct {\n"
        "    const char *name;\n"
        "    uint8_t size;\n"
        "    uint16_t bit_count;\n"
        "    const uint8_t *cover;\n"
        "    const uint8_t *when;\n"
        "    const uint8_t (*bits)[3];\n"
        "} krux_shape_t;\n\n"
        "#define KRUX_SHAPE_COUNT %d\n"
        "extern const krux_shape_t krux_shapes[];\n" % len(SHAPES)
    )


if __name__ == "__main__":
    main()
