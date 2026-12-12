# Runs on the board. Starts the camera and takes whole frames into Python
# as bytes, beside MicroPython's own heap in the large memory.
#
# It checks the size of a frame, that the picture is not one flat value,
# and that two frames taken apart differ, which only a live sensor gives.
import gc
import time

import sensor


def check(name, ok, detail=""):
    if not ok:
        raise AssertionError("%s %s" % (name, detail))
    print("ok", name, detail)


gc.collect()
free_before = gc.mem_free()

sensor.reset()
sensor.reset()  # a second call changes nothing

# the first frames come before the sensor has settled
for _ in range(5):
    sensor.frame_bytes()

w, h, first = sensor.frame_bytes()
check("frame size", len(first) == w * h * 2, "%dx%d, %d bytes" % (w, h, len(first)))

# every 97th pixel, about 12 thousand of them
values = set()
total = 0
count = 0
for i in range(0, len(first) - 1, 2 * 97):
    p = first[i] | (first[i + 1] << 8)
    values.add(p)
    # green, the widest of the three colours in RGB565
    total += (p >> 5) & 0x3F
    count += 1
print("different pixel values in the sample", len(values))
print("mean green level, 0 to 63", total // count)
check("picture is not flat", len(values) > 16)

time.sleep_ms(200)
w2, h2, second = sensor.frame_bytes()
check("same size again", (w2, h2, len(second)) == (w, h, len(first)))
check("two frames differ", first != second)

# Python can still take a large block while the camera holds its buffers
block = bytearray(4 * 1024 * 1024)
check("4 MB taken from the Python heap", len(block) == 4 * 1024 * 1024)
del block, first, second
gc.collect()
print("python heap free before", free_before, "after", gc.mem_free())

sensor.shutdown()
sensor.reset()
w3, h3, third = sensor.frame_bytes()
check("starts again after a stop", len(third) == w * h * 2)
sensor.shutdown()

print("PASS")
