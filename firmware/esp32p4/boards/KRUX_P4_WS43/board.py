# What Krux reads about the board it runs on. This is the Waveshare
# ESP32-P4-WIFI6-Touch-LCD-4.3: a 480 by 800
# panel, a GT911 touch chip and the camera on one I2C bus.
#
# "lcd" is the screen Krux lays its pages out on, 320 wide on every P4 board.
# The C lcd module draws them larger, and "panel_width" is the real width.
# "lcd" width is the long side, as on every Krux board.
config = {
    "type": "p4_ws43",
    "lcd": {"height": 320, "width": 534, "invert": 0, "lcd_type": 0},
    "board_info": {},
    "krux": {
        "pins": {
            "I2C_SDA": 7,
            "I2C_SCL": 8,
        },
        "display": {
            "touch": True,
            "font": [12, 24],
            "font_wide": [24, 24],
            "panel_width": 480,
        },
    },
}
