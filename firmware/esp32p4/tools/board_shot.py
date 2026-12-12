#!/usr/bin/env python3
"""Runs a Python file on a board, then reads back what the screen module
has drawn and saves it as a picture, 320 wide: on a larger screen it is one
pixel for each unit Krux lays its pages out in.

    uv run --no-project --with pyserial --with pillow python \\
        firmware/esp32p4/tools/board_shot.py PORT FILE OUT.png [TIMEOUT]

The file may call shot() itself, more than once, to save OUT.png,
OUT-2.png and so on. If it never does, one picture is taken at its end.
"""
import base64
import pathlib
import subprocess
import sys
import tempfile
import zlib

from PIL import Image

HERE = pathlib.Path(__file__).resolve().parent
W = 320

ON_BOARD = r'''
_shots = [0]
def shot():
    import lcd, deflate, io, binascii, sys
    _shots[0] += 1
    # Krux restarts the board when its watchdog goes hungry for 30 seconds
    feed = lambda: None
    if "krux.wdt" in sys.modules:
        feed = sys.modules["krux.wdt"].wdt.feed
    out = io.BytesIO()
    row = bytearray(%d * 2)
    with deflate.DeflateIO(out, deflate.RAW, 10) as d:
        for y in range(lcd.height()):
            for x in range(%d):
                p = lcd.get_pixel(x, y)
                row[2 * x] = p & 0xFF
                row[2 * x + 1] = p >> 8
            d.write(row)
            feed()
    data = out.getvalue()
    print("SHOT")
    for i in range(0, len(data), 57):
        print(binascii.b2a_base64(data[i:i + 57]).decode().strip())
        feed()
    print("ENDSHOT")
''' % (W, W)


def main():
    port, path, out = sys.argv[1], sys.argv[2], pathlib.Path(sys.argv[3])
    timeout = sys.argv[4] if len(sys.argv) > 4 else "180"
    code = ON_BOARD + pathlib.Path(path).read_text()
    code += "\nif not _shots[0]:\n    shot()\nprint('PASS')\n"
    with tempfile.NamedTemporaryFile("w", suffix=".py") as f:
        f.write(code)
        f.flush()
        run = subprocess.run(
            [sys.executable, str(HERE / "run_on_board.py"), port, f.name, timeout],
            capture_output=True, text=True, check=False)
    count = 0
    lines = iter(run.stdout.splitlines())
    for line in lines:
        if line.strip() != "SHOT":
            print(line)
            continue
        packed = b""
        for part in lines:
            if part.strip() == "ENDSHOT":
                break
            packed += base64.b64decode(part)
        raw = zlib.decompress(packed, wbits=-10)
        H = len(raw) // (2 * W)
        image = Image.new("RGB", (W, H))
        pixels = image.load()
        for i in range(W * H):
            # Krux's byte order: the low byte came first and is the high one
            value = (raw[2 * i] << 8) | raw[2 * i + 1]
            r, g, b = value >> 11, (value >> 5) & 0x3F, value & 0x1F
            pixels[i % W, i // W] = ((r << 3) | (r >> 2), (g << 2) | (g >> 4), (b << 3) | (b >> 2))
        count += 1
        name = out if count == 1 else out.with_name("%s-%d%s" % (out.stem, count, out.suffix))
        image.save(name)
        print("saved", name)
    if run.stderr.strip():
        print(run.stderr.strip())
    sys.exit(run.returncode)


if __name__ == "__main__":
    main()
