# Runs on the board. Shows the camera's live picture for a while through
# the same calls Krux makes, so a person can look at it. Not a pass or fail
# test of the picture: the last line only says how fast it ran.
import time

import lcd
import sensor

SECONDS = 120

lcd.init()
lcd.clear(0)
sensor.reset()
lcd.rotation(2)

start = time.ticks_ms()
frames = 0
while time.ticks_diff(time.ticks_ms(), start) < SECONDS * 1000:
    lcd.display(sensor.snapshot(), oft=(16, 40))
    frames += 1

lcd.rotation(1)
sensor.run(0)
print("frames shown", frames, "in", SECONDS, "seconds")
print("PASS")
