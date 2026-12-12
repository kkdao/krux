# Runs on the board, for a person at the glass. For 40 seconds it draws a
# green dot wherever the touch chip says a finger is, using the chip's own
# numbers unchanged, and then prints the range of numbers it saw. Dots
# under the finger mean Krux can use the chip's numbers as they are.
import time

import lcd
import p4hw

FT6X36 = 0x38
TD_STATUS = 0x02
PN_XH = 0x03
GREEN = 0xE007
WHITE = 0xFFFF
RED = 0x00F8

i2c = p4hw.I2C()
print("chips that answer", [hex(a) for a in i2c.scan()])

lcd.init()
lcd.clear(0)
lcd.draw_string(40, 200, "Drag a finger around", WHITE, 0)
lcd.draw_string(40, 230, "Red corner: top left", WHITE, 0)
lcd.fill_rectangle(0, 0, 30, 30, RED)

xs = []
ys = []
end = time.ticks_add(time.ticks_ms(), 40000)
while time.ticks_diff(end, time.ticks_ms()) > 0:
    if i2c.readfrom_mem(FT6X36, TD_STATUS, 1, mem_size=8)[0] & 0x0F == 1:
        d = i2c.readfrom_mem(FT6X36, PN_XH, 4, mem_size=8)
        x = ((d[0] & 0x0F) << 8) | d[1]
        y = ((d[2] & 0x0F) << 8) | d[3]
        lcd.fill_rectangle(x - 3, y - 3, 7, 7, GREEN)
        if len(xs) < 2000:
            xs.append(x)
            ys.append(y)
    time.sleep_ms(15)

if xs:
    print("touches", len(xs), "x", min(xs), "to", max(xs), "y", min(ys), "to", max(ys))
    print("first", (xs[0], ys[0]), "last", (xs[-1], ys[-1]))
else:
    print("no touch seen")
print("PASS")
