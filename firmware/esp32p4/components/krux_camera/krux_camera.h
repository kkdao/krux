// The camera on the Krux P4 boards, first cut: start the sensor through
// Espressif's esp_video and hand out one frame at a time.
//
// The start up and buffer handling follow kiss-signer's
// main/camera_spike.c (MIT) at f7d7cef1, without that app's screens.
#pragma once

#include <stdbool.h>
#include <stdint.h>
#include "driver/i2c_master.h"

// Starts the sensor on the board's shared I2C bus and begins streaming.
// False on failure, with the reason in krux_camera_error().
bool krux_camera_start(i2c_master_bus_handle_t bus);
const char *krux_camera_error(void);

// The newest frame, RGB565. It stays valid until krux_camera_release().
bool krux_camera_grab(const uint8_t **px, uint32_t *w, uint32_t *h);
void krux_camera_release(void);

// Frames leave the image processor linear, which looks dark on a screen.
// This puts the standard display curve (1/2.2) on them, or takes it off.
// The curve is the one kiss-signer scans with.
bool krux_camera_gamma(bool on);

// The brightness the exposure control aims for, 2 to 235, with 0x50 for an
// ordinary picture. The OV5647 has its own, the OV02C10 is given krux_light.c.
// Only while streaming.
bool krux_camera_light(int level);

bool krux_camera_running(void);
void krux_camera_stop(void);
