// The boards with a MIPI-DSI panel and a GT911 touch chip. Two have the same
// 480x800 glass with an ST7701, on different pins and tuned differently: the
// Guition JC4880P443C and the Waveshare ESP32-P4-WIFI6-Touch-LCD-4.3. The
// Waveshare ESP32-P4-WIFI6-Touch-LCD-5 has a 720x1280 glass with an HX8394.
//
// From kiss-signer's main/board_guition.c and main/board_ws43.c (MIT) at
// 38028871, and main/board_ws5.c at 6f26f3b6. Changed here: the screen stays in the glass's own direction,
// portrait, where kiss-signer turns it in software, so a flush goes out as
// LVGL drew it, and that app's camera, scan and upside down code is gone.
//
// The picture lives in one framebuffer in the large memory, which the chip
// sends to the panel by itself, over and over. A flush only copies into it.
#include <stdbool.h>
#include <stdint.h>
#include <string.h>

#include "driver/gpio.h"
#include "driver/i2c_master.h"
#include "driver/ledc.h"
#include "esp_cache.h"
#include "esp_heap_caps.h"
#include "esp_lcd_mipi_dsi.h"
#include "esp_lcd_panel_io.h"
#include "esp_lcd_panel_ops.h"
#if defined(KRUX_BOARD_WS5)
#include "esp_lcd_hx8394.h"
#else
#include "esp_lcd_st7701.h"
#endif
#include "esp_ldo_regulator.h"
#include "esp_log.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "lvgl.h"

#include "krux_board.h"

static const char *TAG = "krux";

#define DSI_LANES             2
#define DSI_PHY_LDO_CHAN      3
#define DSI_PHY_LDO_MV        2500

#if defined(KRUX_BOARD_GUITION43)
#define LCD_RST_GPIO     5
#define LCD_BL_GPIO      23
#define LCD_BL_PWM_FREQ  20000
#define LCD_BL_INVERTED  0
#define DSI_LANE_BITRATE_MBPS 500
#define DPI_CLOCK_MHZ    34
#define HSYNC_PULSE      12
#define HSYNC_BACK       42
#define HSYNC_FRONT      42
#define VSYNC_PULSE      2
#define VSYNC_BACK       8
#define VSYNC_FRONT      166
// Neither of the touch chip's reset and interrupt lines reaches the P4.
#define TOUCH_RST_GPIO   GPIO_NUM_NC

// This glass's own tuning, as kiss-signer sends it.
static const st7701_lcd_init_cmd_t s_init[] = {
    {0xFF, (uint8_t[]){0x77, 0x01, 0x00, 0x00, 0x13}, 5, 0},
    {0xEF, (uint8_t[]){0x08}, 1, 0},
    {0xFF, (uint8_t[]){0x77, 0x01, 0x00, 0x00, 0x10}, 5, 0},
    {0xC0, (uint8_t[]){0x63, 0x00}, 2, 0},
    {0xC1, (uint8_t[]){0x0D, 0x02}, 2, 0},
    {0xC2, (uint8_t[]){0x10, 0x08}, 2, 0},
    {0xCC, (uint8_t[]){0x10}, 1, 0},
    {0xB0, (uint8_t[]){0x80, 0x09, 0x53, 0x0C, 0xD0, 0x07, 0x0C, 0x09, 0x09, 0x28, 0x06, 0xD4, 0x13, 0x69, 0x2B, 0x71}, 16, 0},
    {0xB1, (uint8_t[]){0x80, 0x94, 0x5A, 0x10, 0xD3, 0x06, 0x0A, 0x08, 0x08, 0x25, 0x03, 0xD3, 0x12, 0x66, 0x6A, 0x0D}, 16, 0},
    {0xFF, (uint8_t[]){0x77, 0x01, 0x00, 0x00, 0x11}, 5, 0},
    {0xB0, (uint8_t[]){0x5D}, 1, 0},
    {0xB1, (uint8_t[]){0x58}, 1, 0},
    {0xB2, (uint8_t[]){0x87}, 1, 0},
    {0xB3, (uint8_t[]){0x80}, 1, 0},
    {0xB5, (uint8_t[]){0x4E}, 1, 0},
    {0xB7, (uint8_t[]){0x85}, 1, 0},
    {0xB8, (uint8_t[]){0x21}, 1, 0},
    {0xB9, (uint8_t[]){0x10, 0x1F}, 2, 0},
    {0xBB, (uint8_t[]){0x03}, 1, 0},
    {0xBC, (uint8_t[]){0x00}, 1, 0},
    {0xC1, (uint8_t[]){0x78}, 1, 0},
    {0xC2, (uint8_t[]){0x78}, 1, 0},
    {0xD0, (uint8_t[]){0x88}, 1, 0},
    {0xE0, (uint8_t[]){0x00, 0x3A, 0x02}, 3, 0},
    {0xE1, (uint8_t[]){0x04, 0xA0, 0x00, 0xA0, 0x05, 0xA0, 0x00, 0xA0, 0x00, 0x40, 0x40}, 11, 0},
    {0xE2, (uint8_t[]){0x30, 0x00, 0x40, 0x40, 0x32, 0xA0, 0x00, 0xA0, 0x00, 0xA0, 0x00, 0xA0, 0x00}, 13, 0},
    {0xE3, (uint8_t[]){0x00, 0x00, 0x33, 0x33}, 4, 0},
    {0xE4, (uint8_t[]){0x44, 0x44}, 2, 0},
    {0xE5, (uint8_t[]){0x09, 0x2E, 0xA0, 0xA0, 0x0B, 0x30, 0xA0, 0xA0, 0x05, 0x2A, 0xA0, 0xA0, 0x07, 0x2C, 0xA0, 0xA0}, 16, 0},
    {0xE6, (uint8_t[]){0x00, 0x00, 0x33, 0x33}, 4, 0},
    {0xE7, (uint8_t[]){0x44, 0x44}, 2, 0},
    {0xE8, (uint8_t[]){0x08, 0x2D, 0xA0, 0xA0, 0x0A, 0x2F, 0xA0, 0xA0, 0x04, 0x29, 0xA0, 0xA0, 0x06, 0x2B, 0xA0, 0xA0}, 16, 0},
    {0xEB, (uint8_t[]){0x00, 0x00, 0x4E, 0x4E, 0x00, 0x00, 0x00}, 7, 0},
    {0xEC, (uint8_t[]){0x08, 0x01}, 2, 0},
    {0xED, (uint8_t[]){0xB0, 0x2B, 0x98, 0xA4, 0x56, 0x7F, 0xFF, 0xFF, 0xFF, 0xFF, 0xF7, 0x65, 0x4A, 0x89, 0xB2, 0x0B}, 16, 0},
    {0xEF, (uint8_t[]){0x08, 0x08, 0x08, 0x45, 0x3F, 0x54}, 6, 0},
    {0xFF, (uint8_t[]){0x77, 0x01, 0x00, 0x00, 0x00}, 5, 0},
    {0x11, (uint8_t[]){0x00}, 1, 120},
    {0x29, (uint8_t[]){0x00}, 1, 20},
};

#elif defined(KRUX_BOARD_WS43)
#define LCD_RST_GPIO     27
#define LCD_BL_GPIO      26
#define LCD_BL_PWM_FREQ  5000
// The backlight sits behind a part that turns the signal round, so it is
// turned round once more and a duty still means how bright.
#define LCD_BL_INVERTED  1
#define DSI_LANE_BITRATE_MBPS 500
#define DPI_CLOCK_MHZ    30
#define HSYNC_PULSE      12
#define HSYNC_BACK       42
#define HSYNC_FRONT      42
#define VSYNC_PULSE      8
#define VSYNC_BACK       2
#define VSYNC_FRONT      60
#define TOUCH_RST_GPIO   GPIO_NUM_23

// Waveshare's tuning for this glass, from their board package
// (esp32_p4_wifi6_touch_lcd_4_3, Apache-2.0).
static const st7701_lcd_init_cmd_t s_init[] = {
    {0xFF, (uint8_t[]){0x77, 0x01, 0x00, 0x00, 0x13}, 5, 0},
    {0xEF, (uint8_t[]){0x08}, 1, 0},
    {0xFF, (uint8_t[]){0x77, 0x01, 0x00, 0x00, 0x10}, 5, 0},
    {0xC0, (uint8_t[]){0x63, 0x00}, 2, 0},
    {0xC1, (uint8_t[]){0x0D, 0x02}, 2, 0},
    {0xC2, (uint8_t[]){0x17, 0x08}, 2, 0},
    {0xCC, (uint8_t[]){0x10}, 1, 0},
    {0xB0, (uint8_t[]){0x40, 0xC9, 0x94, 0x0E, 0x10, 0x05, 0x0B, 0x09, 0x08, 0x26, 0x04, 0x52, 0x10, 0x69, 0x6B, 0x69}, 16, 0},
    {0xB1, (uint8_t[]){0x40, 0xD2, 0x98, 0x0C, 0x92, 0x07, 0x09, 0x08, 0x07, 0x25, 0x02, 0x0E, 0x0C, 0x6E, 0x78, 0x55}, 16, 0},
    {0xFF, (uint8_t[]){0x77, 0x01, 0x00, 0x00, 0x11}, 5, 0},
    {0xB0, (uint8_t[]){0x5D}, 1, 0},
    {0xB1, (uint8_t[]){0x4E}, 1, 0},
    {0xB2, (uint8_t[]){0x87}, 1, 0},
    {0xB3, (uint8_t[]){0x80}, 1, 0},
    {0xB5, (uint8_t[]){0x4E}, 1, 0},
    {0xB7, (uint8_t[]){0x85}, 1, 0},
    {0xB8, (uint8_t[]){0x21}, 1, 0},
    {0xB9, (uint8_t[]){0x10, 0x1F}, 2, 0},
    {0xBB, (uint8_t[]){0x03}, 1, 0},
    {0xBC, (uint8_t[]){0x00}, 1, 0},
    {0xC1, (uint8_t[]){0x78}, 1, 0},
    {0xC2, (uint8_t[]){0x78}, 1, 0},
    {0xD0, (uint8_t[]){0x88}, 1, 0},
    {0xE0, (uint8_t[]){0x00, 0x3A, 0x02}, 3, 0},
    {0xE1, (uint8_t[]){0x04, 0xA0, 0x00, 0xA0, 0x05, 0xA0, 0x00, 0xA0, 0x00, 0x40, 0x40}, 11, 0},
    {0xE2, (uint8_t[]){0x30, 0x00, 0x40, 0x40, 0x32, 0xA0, 0x00, 0xA0, 0x00, 0xA0, 0x00, 0xA0, 0x00}, 13, 0},
    {0xE3, (uint8_t[]){0x00, 0x00, 0x33, 0x33}, 4, 0},
    {0xE4, (uint8_t[]){0x44, 0x44}, 2, 0},
    {0xE5, (uint8_t[]){0x09, 0x2E, 0xA0, 0xA0, 0x0B, 0x30, 0xA0, 0xA0, 0x05, 0x2A, 0xA0, 0xA0, 0x07, 0x2C, 0xA0, 0xA0}, 16, 0},
    {0xE6, (uint8_t[]){0x00, 0x00, 0x33, 0x33}, 4, 0},
    {0xE7, (uint8_t[]){0x44, 0x44}, 2, 0},
    {0xE8, (uint8_t[]){0x08, 0x2D, 0xA0, 0xA0, 0x0A, 0x2F, 0xA0, 0xA0, 0x04, 0x29, 0xA0, 0xA0, 0x06, 0x2B, 0xA0, 0xA0}, 16, 0},
    {0xEB, (uint8_t[]){0x00, 0x00, 0x4E, 0x4E, 0x00, 0x00, 0x00}, 7, 0},
    {0xEC, (uint8_t[]){0x08, 0x01}, 2, 0},
    {0xED, (uint8_t[]){0xB0, 0x2B, 0x98, 0xA4, 0x56, 0x7F, 0xFF, 0xFF, 0xFF, 0xFF, 0xF7, 0x65, 0x4A, 0x89, 0xB2, 0x0B}, 16, 0},
    {0xEF, (uint8_t[]){0x08, 0x08, 0x08, 0x45, 0x3F, 0x54}, 6, 0},
    {0xFF, (uint8_t[]){0x77, 0x01, 0x00, 0x00, 0x00}, 5, 0},
    {0x11, (uint8_t[]){0x00}, 0, 120},
    {0x29, (uint8_t[]){0x00}, 0, 0},
};

#elif defined(KRUX_BOARD_WS5)
#define LCD_RST_GPIO     27
// this panel is in reset while the line is high
#define LCD_RST_HIGH     1
#define LCD_BL_GPIO      26
#define LCD_BL_PWM_FREQ  5000
#define LCD_BL_INVERTED  0
#define DSI_LANE_BITRATE_MBPS 700
#define DPI_CLOCK_MHZ    58
#define HSYNC_PULSE      20
#define HSYNC_BACK       20
#define HSYNC_FRONT      40
#define VSYNC_PULSE      4
#define VSYNC_BACK       10
#define VSYNC_FRONT      24
// Neither of the touch chip's reset and interrupt lines reaches the P4.
#define TOUCH_RST_GPIO   GPIO_NUM_NC
// The chip that feeds the panel sits on the I2C bus. Waveshare's own driver
// sends it these four pairs before it starts the panel, with a pause before
// the last one. Their code does not name the part.
#define PANEL_POWER_ADDR 0x45
static const uint8_t s_panel_power[4][2] = {{0x95, 0x11}, {0x95, 0x17}, {0x96, 0x00}, {0x96, 0xFF}};

#else
#error "board_dsi.c does not know this board"
#endif

// The clock the DSI part starts from. ESP-IDF's default is one that chips
// from revision 3 on do not have, and zero lets the driver pick there.
#if CONFIG_ESP32P4_REV_MIN_FULL >= 300
#define DSI_PHY_CLK 0
#else
#define DSI_PHY_CLK MIPI_DSI_PHY_CLK_SRC_DEFAULT
#endif

#ifndef LCD_RST_HIGH
#define LCD_RST_HIGH 0
#endif

static esp_lcd_panel_io_handle_t s_io;
static esp_lcd_panel_handle_t s_panel;
static uint16_t *s_fb;
static lv_display_t *s_disp;
static volatile uint32_t s_flushes;

// The C6's CHIP_PU pad is GPIO54 on this board. Level first so setting the
// pad up never drives it high, then latched.
#define C6_RESET_GPIO GPIO_NUM_54
void krux_board_radio_hold(void) {
    gpio_set_level(C6_RESET_GPIO, 0);
    gpio_config_t io = {.pin_bit_mask = 1ULL << C6_RESET_GPIO,
                        .mode = GPIO_MODE_INPUT_OUTPUT};
    ESP_ERROR_CHECK(gpio_config(&io));
    gpio_set_level(C6_RESET_GPIO, 0);
    gpio_hold_en(C6_RESET_GPIO);
    ESP_LOGW(TAG, "C6 radio held in reset (GPIO54 low)");
}

bool krux_board_radio_is_held(void) {
    return gpio_get_level(C6_RESET_GPIO) == 0;
}

void krux_board_backlight_on(void) {
    ledc_timer_config_t t = {.speed_mode = LEDC_LOW_SPEED_MODE, .timer_num = LEDC_TIMER_0,
                             .duty_resolution = LEDC_TIMER_10_BIT,
                             .freq_hz = LCD_BL_PWM_FREQ, .clk_cfg = LEDC_AUTO_CLK};
    ESP_ERROR_CHECK(ledc_timer_config(&t));
    ledc_channel_config_t c = {.gpio_num = LCD_BL_GPIO, .speed_mode = LEDC_LOW_SPEED_MODE,
                               .channel = LEDC_CHANNEL_0, .timer_sel = LEDC_TIMER_0,
                               .duty = 1023, .flags.output_invert = LCD_BL_INVERTED};
    ESP_ERROR_CHECK(ledc_channel_config(&c));
}

void krux_board_backlight_level(int pct) {
    if (pct < 0) {
        pct = 0;
    }
    if (pct > 100) {
        pct = 100;
    }
    ledc_set_duty(LEDC_LOW_SPEED_MODE, LEDC_CHANNEL_0, (uint32_t)pct * 1023 / 100);
    ledc_update_duty(LEDC_LOW_SPEED_MODE, LEDC_CHANNEL_0);
}

// One I2C bus for the touch controller and the camera's control lines.
#define I2C_SDA_GPIO 7
#define I2C_SCL_GPIO 8
static i2c_master_bus_handle_t s_i2c_bus;

i2c_master_bus_handle_t krux_board_i2c_bus(void) {
    if (!s_i2c_bus) {
        i2c_master_bus_config_t cfg = {.i2c_port = I2C_NUM_0, .sda_io_num = I2C_SDA_GPIO,
                                       .scl_io_num = I2C_SCL_GPIO,
                                       .clk_source = I2C_CLK_SRC_DEFAULT,
                                       .glitch_ignore_cnt = 7,
                                       .flags.enable_internal_pullup = true};
        if (i2c_new_master_bus(&cfg, &s_i2c_bus) != ESP_OK) {
            s_i2c_bus = NULL;
            return NULL;
        }
        // The touch chip is reset once, here, where its line is a real pin,
        // so it answers whoever uses the bus first.
        if (TOUCH_RST_GPIO != GPIO_NUM_NC) {
            gpio_config_t rst = {.pin_bit_mask = 1ULL << (TOUCH_RST_GPIO & 63),
                                 .mode = GPIO_MODE_OUTPUT};
            gpio_config(&rst);
            gpio_set_level(TOUCH_RST_GPIO, 0);
            vTaskDelay(pdMS_TO_TICKS(10));
            gpio_set_level(TOUCH_RST_GPIO, 1);
            vTaskDelay(pdMS_TO_TICKS(100));
        }
    }
    return s_i2c_bus;
}

// The driver copied the flush into the framebuffer.
static bool copied(esp_lcd_panel_handle_t panel, esp_lcd_dpi_panel_event_data_t *e, void *u) {
    (void)panel;
    (void)e;
    (void)u;
    s_flushes++;
    if (s_disp) {
        lv_display_flush_ready(s_disp);
    }
    return false;
}

static void flush(lv_display_t *disp, const lv_area_t *area, uint8_t *px_map) {
    if (esp_lcd_panel_draw_bitmap(s_panel, area->x1, area->y1, area->x2 + 1, area->y2 + 1,
            px_map) != ESP_OK) {
        lv_display_flush_ready(disp);
    }
}

void krux_board_panel_black(void) {
    if (s_fb) {
        const size_t n = (size_t)KRUX_SCREEN_W * KRUX_SCREEN_H * 2;
        memset(s_fb, 0, n);
        esp_cache_msync(s_fb, n,
            ESP_CACHE_MSYNC_FLAG_DIR_C2M | ESP_CACHE_MSYNC_FLAG_UNALIGNED);
    }
}

uint32_t krux_board_flush_count(void) {
    return s_flushes;
}

static void lv_tick_cb(void *a) {
    (void)a;
    lv_tick_inc(2);
}

#ifdef PANEL_POWER_ADDR
// Not every board may carry this chip, so one that does not answer is only
// written to the log.
static void panel_power_on(void) {
    i2c_master_bus_handle_t bus = krux_board_i2c_bus();
    if (!bus || i2c_master_probe(bus, PANEL_POWER_ADDR, 100) != ESP_OK) {
        ESP_LOGW(TAG, "panel power chip: no answer");
        return;
    }
    const i2c_device_config_t cfg = {.dev_addr_length = I2C_ADDR_BIT_LEN_7,
                                     .device_address = PANEL_POWER_ADDR,
                                     .scl_speed_hz = 100000};
    i2c_master_dev_handle_t dev;
    if (i2c_master_bus_add_device(bus, &cfg, &dev) != ESP_OK) {
        ESP_LOGW(TAG, "panel power chip: not added");
        return;
    }
    for (int i = 0; i < 4; i++) {
        if (i == 3) {
            vTaskDelay(pdMS_TO_TICKS(100));
        }
        if (i2c_master_transmit(dev, s_panel_power[i], 2, 50) != ESP_OK) {
            ESP_LOGW(TAG, "panel power chip: write %d refused", i);
        }
    }
    i2c_master_bus_rm_device(dev);
    vTaskDelay(pdMS_TO_TICKS(100));
}
#endif

lv_display_t *krux_board_display_start(void) {
#ifdef PANEL_POWER_ADDR
    panel_power_on();
#endif
    esp_ldo_channel_handle_t ldo = NULL;
    esp_ldo_channel_config_t ldo_cfg = {.chan_id = DSI_PHY_LDO_CHAN,
                                        .voltage_mv = DSI_PHY_LDO_MV};
    ESP_ERROR_CHECK(esp_ldo_acquire_channel(&ldo_cfg, &ldo));
    esp_lcd_dsi_bus_handle_t dsi = NULL;
    esp_lcd_dsi_bus_config_t bus_cfg = {.bus_id = 0, .num_data_lanes = DSI_LANES,
                                        .phy_clk_src = DSI_PHY_CLK,
                                        .lane_bit_rate_mbps = DSI_LANE_BITRATE_MBPS};
    ESP_ERROR_CHECK(esp_lcd_new_dsi_bus(&bus_cfg, &dsi));
    vTaskDelay(pdMS_TO_TICKS(50));
    esp_lcd_dbi_io_config_t dbi_cfg = {.virtual_channel = 0, .lcd_cmd_bits = 8,
                                       .lcd_param_bits = 8};
    ESP_ERROR_CHECK(esp_lcd_new_panel_io_dbi(dsi, &dbi_cfg, &s_io));
    esp_lcd_dpi_panel_config_t dpi_cfg = {
        .dpi_clk_src = MIPI_DSI_DPI_CLK_SRC_DEFAULT, .dpi_clock_freq_mhz = DPI_CLOCK_MHZ,
        .virtual_channel = 0, .in_color_format = LCD_COLOR_FMT_RGB565,
        .out_color_format = LCD_COLOR_FMT_RGB565, .num_fbs = 1,
        .video_timing = {.h_size = KRUX_SCREEN_W, .v_size = KRUX_SCREEN_H,
                         .hsync_pulse_width = HSYNC_PULSE, .hsync_back_porch = HSYNC_BACK,
                         .hsync_front_porch = HSYNC_FRONT, .vsync_pulse_width = VSYNC_PULSE,
                         .vsync_back_porch = VSYNC_BACK, .vsync_front_porch = VSYNC_FRONT}};
#if defined(KRUX_BOARD_WS5)
    // the driver's own start up table is Waveshare's for this glass
    hx8394_vendor_config_t vendor = {
        .mipi_config = {.dsi_bus = dsi, .dpi_config = &dpi_cfg, .lane_num = DSI_LANES}};
#else
    st7701_vendor_config_t vendor = {
        .mipi_config = {.dsi_bus = dsi, .dpi_config = &dpi_cfg},
        .init_cmds = s_init,
        .init_cmds_size = sizeof(s_init) / sizeof(s_init[0]),
        .flags.use_mipi_interface = 1};
#endif
    esp_lcd_panel_dev_config_t panel_cfg = {.reset_gpio_num = LCD_RST_GPIO,
                                            .rgb_ele_order = LCD_RGB_ELEMENT_ORDER_RGB,
                                            .bits_per_pixel = 16,
                                            .flags.reset_active_high = LCD_RST_HIGH,
                                            .vendor_config = &vendor};
#if defined(KRUX_BOARD_WS5)
    ESP_ERROR_CHECK(esp_lcd_new_panel_hx8394(s_io, &panel_cfg, &s_panel));
#else
    ESP_ERROR_CHECK(esp_lcd_new_panel_st7701(s_io, &panel_cfg, &s_panel));
#endif
    ESP_ERROR_CHECK(esp_lcd_panel_reset(s_panel));
    ESP_ERROR_CHECK(esp_lcd_panel_init(s_panel));
    ESP_ERROR_CHECK(esp_lcd_panel_disp_on_off(s_panel, true));

    // the framebuffer holds noise at power on
    ESP_ERROR_CHECK(esp_lcd_dpi_panel_get_frame_buffer(s_panel, 1, (void **)&s_fb));
    krux_board_panel_black();
    esp_lcd_dpi_panel_event_callbacks_t cbs = {.on_color_trans_done = copied};
    ESP_ERROR_CHECK(esp_lcd_dpi_panel_register_event_callbacks(s_panel, &cbs, NULL));

    lv_init();
    const esp_timer_create_args_t tcfg = {.callback = lv_tick_cb, .name = "lvtick"};
    esp_timer_handle_t tick;
    ESP_ERROR_CHECK(esp_timer_create(&tcfg, &tick));
    ESP_ERROR_CHECK(esp_timer_start_periodic(tick, 2000));  // 2 ms LVGL tick

    lv_display_t *disp = lv_display_create(KRUX_SCREEN_W, KRUX_SCREEN_H);
    if (!disp) {
        ESP_LOGE(TAG, "lv_display_create failed");
        abort();
    }
    lv_display_set_color_format(disp, LV_COLOR_FORMAT_RGB565);
    // One partial buffer of 32 lines, 30 KB, or 45 on the 5 inch. LVGL draws fastest into
    // internal memory, and a second one would gain nothing, as the copy into
    // the framebuffer is done by the same core before a flush returns.
    const size_t bufsz = (size_t)KRUX_SCREEN_W * 32 * 2;
    void *buf = heap_caps_aligned_alloc(64, bufsz, MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT);
    if (!buf) {
        ESP_LOGE(TAG, "display buffer: %u bytes not free in internal memory",
            (unsigned)bufsz);
        abort();
    }
    lv_display_set_buffers(disp, buf, NULL, bufsz, LV_DISPLAY_RENDER_MODE_PARTIAL);
    lv_display_set_flush_cb(disp, flush);
    s_disp = disp;
    return disp;
}
