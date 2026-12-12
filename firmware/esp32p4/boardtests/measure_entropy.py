# Runs on the board. Prints what Krux's entropy page would measure on what
# the lens sees now: Shannon's entropy in bits a pixel and the deviation
# index, with the display curve on (what Krux takes) and off. Run it once
# on an ordinary scene and once with the lens covered.
import math
import time

import sensor
import shannon

sensor.reset()
for gamma in (True, False):
    sensor.gamma(gamma)
    for _ in range(5):
        sensor.skip_frames()
    for _ in range(4):
        img = sensor.snapshot()
        stats = img.get_statistics()
        lab = (stats.l_stdev(), stats.a_stdev(), stats.b_stdev())
        # as CameraEntropy.rms_value
        index = int(math.sqrt(sum(v * v for v in lab) / 3))
        data = img.to_bytes()
        green = sum(
            ((data[i] | data[i + 1] << 8) >> 5) & 0x3F for i in range(0, 153600, 64)
        )
        print(
            "curve %s, %.2f bits/px, index %d, L A B %s, mean green %d of 63"
            % (
                "on" if gamma else "off",
                shannon.entropy_img16b(data),
                index,
                lab,
                green // 2400,
            )
        )
        time.sleep_ms(200)

start = time.ticks_ms()
for _ in range(30):
    sensor.snapshot()
print("30 pictures in", time.ticks_diff(time.ticks_ms(), start), "ms")
sensor.smooth(True)
start = time.ticks_ms()
for _ in range(30):
    sensor.snapshot()
print("30 smoothed in", time.ticks_diff(time.ticks_ms(), start), "ms")
sensor.run(0)
print("PASS")
