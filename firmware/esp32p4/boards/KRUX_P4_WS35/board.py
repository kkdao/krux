# What Krux reads about the board it runs on. This is the Waveshare
# ESP32-P4-WIFI6-Touch-LCD-3.5: a 320 by 480 panel, an FT6336 touch chip and
# the camera on one I2C bus.
#
# "lcd" width is the long side, as on every Krux board.
config = {
    "type": "p4_ws35",
    "lcd": {"height": 320, "width": 480, "invert": 0, "lcd_type": 0},
    "board_info": {},
    "krux": {
        "pins": {
            "TOUCH_IRQ": 50,
            "I2C_SDA": 7,
            "I2C_SCL": 8,
        },
        "display": {
            "touch": True,
            "font": [12, 24],
            "font_wide": [24, 24],
        },
    },
}
