# The HX8394's driver

The panel on the Waveshare ESP32-P4-WIFI6-Touch-LCD-5. The copy in ESP-IDF's
registry opens an I2C driver of its own on the pins the touch chip and the
camera use here, so this one is used in its place.

These files are Waveshare's `esp_lcd_hx8394` 1.0.3 (MIT, see LICENSE), as Kern
trimmed them at cbd9802 and kiss-signer carries them in
`components/esp_lcd_hx8394` at 6f26f3b6. Changed against Waveshare's: a field
renamed for ESP-IDF 6, and the I2C code taken out. What it did, switching on
the panel's power, is in `krux_board/board_dsi.c`. Only comments differ from
kiss-signer's copy.

`cmodules/p4/lcd/micropython.cmake` compiles the driver into the boards that
have this panel.
