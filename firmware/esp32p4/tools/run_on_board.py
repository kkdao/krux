#!/usr/bin/env python3
"""Runs a Python file on a board through MicroPython's raw prompt and
prints what it printed. Exit code 0 only if the script ended without an
exception and its last line is "PASS". The board is restarted afterwards,
unless --stay is given after the other arguments.

    uv run --no-project --with pyserial python firmware/esp32p4/tools/run_on_board.py PORT FILE
"""
import sys
import time

import serial


# Krux is stopped to run the file, and Krux's watchdog restarts the board
# when it is not fed for 30 seconds. So a timer feeds it meanwhile.
FEED = b"""import sys as _s, machine as _m
def _feed(_t):
    _w = _s.modules.get("krux.wdt")
    if _w:
        _w.wdt.feed()
_m.Timer(1, mode=_m.Timer.PERIODIC, period=5000, callback=_feed)
"""


def read_until(port, marker, timeout):
    data = b""
    end = time.time() + timeout
    while time.time() < end:
        data += port.read(4096)
        if marker in data:
            return data
    raise SystemExit("no answer from the board, got %r" % data[-200:])


def main():
    name, path = sys.argv[1], sys.argv[2]
    timeout = float(sys.argv[3]) if len(sys.argv) > 3 else 120
    with open(path, "rb") as f:
        code = FEED + f.read()
    # The board's reset and boot lines hang on RTS and DTR. Both are set
    # before the port opens, and if the board restarts anyway the start up
    # text is read away before anything is sent.
    port = serial.Serial(baudrate=115200, timeout=0.1)
    port.dtr = False
    port.rts = False
    port.port = name
    port.open()
    quiet = time.time() + 1.5
    while time.time() < quiet:
        if port.read(4096):
            quiet = time.time() + 1.5
    # Krux starts by itself and takes a few seconds before it listens, so
    # the stop key is sent until the Python prompt answers
    seen = b""
    end = time.time() + 30
    while b">>> " not in seen[-40:]:
        if time.time() > end:
            raise SystemExit("no prompt from the board, got %r" % seen[-200:])
        port.write(b"\x03")
        time.sleep(0.5)
        seen += port.read(4096)
    time.sleep(0.3)
    port.reset_input_buffer()
    port.write(b"\r\x01")
    read_until(port, b"raw REPL; CTRL-B to exit\r\n>", 5)
    # sent in small pieces, the UART prompt has no flow control
    for i in range(0, len(code), 128):
        port.write(code[i : i + 128])
        time.sleep(0.02)
    port.write(b"\x04")
    # what the script printed follows the OK, some of it in the same read
    data = read_until(port, b"OK", 5).split(b"OK", 1)[1]
    end = time.time() + timeout
    while b"\x04>" not in data:
        if time.time() > end:
            raise SystemExit("the script did not finish, got %r" % data[-200:])
        data += port.read(4096)
    if "--stay" not in sys.argv:
        # back to Krux, which the board starts by itself
        port.write(b"import machine\rmachine.reset()\r\x04")
        time.sleep(0.3)
    port.write(b"\x02")
    port.close()
    out, err = data[: -len(b"\x04>")].split(b"\x04", 1)
    out = out.decode("utf-8", "replace")
    err = err.decode("utf-8", "replace")
    sys.stdout.write(out)
    if err.strip():
        sys.stdout.write(err)
        raise SystemExit(1)
    lines = out.strip().splitlines()
    if not lines or lines[-1].strip() != "PASS":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
