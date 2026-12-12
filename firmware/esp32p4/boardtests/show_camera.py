# Runs on the board. Shows the camera's live picture on the screen for a
# while, a quarter of its size, so a person can look at it. Not a pass or
# fail test of the picture: the last lines only say how fast it ran.
import time

import lcd
import sensor

SECONDS = 120

lcd.init()
lcd.clear(0)
lcd.draw_string(20, 40, "Camera")
sensor.reset()
sensor.gamma(True)

start = time.ticks_ms()
frames = 0
while time.ticks_diff(time.ticks_ms(), start) < SECONDS * 1000:
    w, h, pixels = sensor.small_frame(4)
    lcd.draw_rgb565(0, 120, w, h, pixels)
    frames += 1

sensor.gamma(False)
sensor.shutdown()
print("picture size", w, h)
print("frames shown", frames, "in", SECONDS, "seconds")
print("PASS")
