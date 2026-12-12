# The OV02C10's driver

The camera sensor on the Guition JC4880P443C. Espressif's `esp_cam_sensor`,
at the version these boards build, has no driver for it.

These files are Espressif's (Apache-2.0, see the notice in each), as
kiss-signer carries them in `components/esp_cam_sensor/sensors/ov02c10` at
38028871, unchanged here. kiss-signer's `VENDOR.kiss.md` lists its two
changes: the black pedestal in `ov02c10_settings.h` is zero, and `tline_ns`
is filled in.

`cmodules/p4/sensor/micropython.cmake` compiles the driver into boards that
have the sensor, with the settings its Kconfig file would give it.
