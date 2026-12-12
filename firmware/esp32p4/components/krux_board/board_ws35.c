// The Waveshare ESP32-P4-WIFI6-Touch-LCD-3.5: an ST7796 over SPI, 320x480,
// the backlight PWM, and the C6 radio chip held in reset.
//
// From kiss-signer's main/board_ws35.c (MIT) at f7d7cef1. Changed here: the
// screen stays in the glass's own direction, portrait, where kiss-signer
// turns it to landscape in the controller, and that app's camera, scan and
// upside down code is gone. Touch and the battery chip are not in yet.
//
// There is no framebuffer on this board. An SPI panel holds its picture in
// its own memory and the only way in is esp_lcd_panel_draw_bitmap, so every
// pixel crosses one SPI bus. krux_board_blit is the one door, for LVGL's
// flushes and later for camera frames.
#include <stdbool.h>
#include <stdint.h>
#include <string.h>

#include "driver/gpio.h"
#include "driver/i2c_master.h"
#include "driver/ledc.h"
#include "driver/spi_master.h"
#include "esp_cache.h"
#include "esp_heap_caps.h"
#include "esp_lcd_panel_io.h"
#include "esp_lcd_panel_ops.h"
#include "esp_lcd_st7796.h"
#include "esp_log.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/semphr.h"
#include "freertos/task.h"
#include "lvgl.h"

#include "krux_board.h"

static const char *TAG = "krux";

// ST7796 on SPI2. 80 MHz and mode 3 are what Waveshare's own code uses.
#define LCD_SPI_HOST    SPI2_HOST
#define LCD_MOSI_GPIO   20
#define LCD_CLK_GPIO    21
#define LCD_CS_GPIO     23
#define LCD_DC_GPIO     26
#define LCD_RST_GPIO    27
#define LCD_PCLK_HZ     (80 * 1000 * 1000)
#define LCD_SPI_MODE    3
#define LCD_BL_GPIO     28
#define LCD_BL_PWM_FREQ 20000

// Portrait, the glass's own direction: mirror x and no swap, the values
// Waveshare's code uses for an upright portrait picture.
#define LCD_SWAP_XY  0
#define LCD_MIRROR_X 1
#define LCD_MIRROR_Y 0

static esp_lcd_panel_io_handle_t s_io;
static esp_lcd_panel_handle_t s_panel;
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
                               .duty = 1023};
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
#define TOUCH_RST_GPIO 29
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
        // The touch chip's reset line is a real pin on this board. It is
        // pulsed once, here, so the chip answers whoever uses the bus first.
        // An FT6336 takes up to 300 ms after reset before it does.
        gpio_config_t rst = {.pin_bit_mask = 1ULL << TOUCH_RST_GPIO, .mode = GPIO_MODE_OUTPUT};
        gpio_config(&rst);
        gpio_set_level(TOUCH_RST_GPIO, 0);
        vTaskDelay(pdMS_TO_TICKS(10));
        gpio_set_level(TOUCH_RST_GPIO, 1);
        vTaskDelay(pdMS_TO_TICKS(300));
    }
    return s_i2c_bus;
}

// ---- the transport: one SPI bus, two clients ----
//
// LVGL's flushes are asynchronous: the callback that runs when a transfer
// is done hands the buffer back with lv_display_flush_ready. A camera blit
// waits for its own transfer. The SPI driver completes transfers in the
// order they were issued, so a small ring remembering who issued each one
// routes the completion. It is deeper than the driver's queue, so it cannot
// wrap.
static SemaphoreHandle_t s_issue;     // one issuer at a time
static SemaphoreHandle_t s_cam_done;  // the camera's transfer completed
static uint8_t s_ring[16];
static volatile uint8_t s_rd, s_wr;
enum { WHO_LVGL = 1, WHO_CAM = 2 };

static bool spi_trans_done(esp_lcd_panel_io_handle_t io, esp_lcd_panel_io_event_data_t *e,
    void *u) {
    (void)io;
    (void)e;
    (void)u;
    uint8_t who = s_ring[s_rd++ & 15];
    BaseType_t hp = pdFALSE;
    if (who == WHO_LVGL) {
        s_flushes++;
        if (s_disp) {
            lv_display_flush_ready(s_disp);
        }
    } else {
        xSemaphoreGiveFromISR(s_cam_done, &hp);
    }
    return hp == pdTRUE;
}

// A transfer that was never queued never completes, so its ring entry is
// taken back before anyone else can issue, and the caller is told.
bool krux_board_blit(int x1, int y1, int x2, int y2, const void *px, bool cam) {
    xSemaphoreTake(s_issue, portMAX_DELAY);
    s_ring[s_wr++ & 15] = cam ? WHO_CAM : WHO_LVGL;
    esp_err_t err = esp_lcd_panel_draw_bitmap(s_panel, x1, y1, x2, y2, px);
    if (err != ESP_OK) {
        s_wr--;
    }
    xSemaphoreGive(s_issue);
    if (err != ESP_OK) {
        return false;
    }
    if (cam) {
        xSemaphoreTake(s_cam_done, portMAX_DELAY);
    }
    return true;
}

void krux_board_panel_black(void) {
    static uint16_t s_black[KRUX_SCREEN_W * 16] __attribute__((aligned(64)));
    if (!s_panel) {
        return;
    }
    for (int y = 0; y < KRUX_SCREEN_H; y += 16) {
        (void)krux_board_blit(0, y, KRUX_SCREEN_W, y + 16, s_black, true);
    }
}

uint32_t krux_board_flush_count(void) {
    return s_flushes;
}

// The canvas is the panel. The one change on the way out is the byte order:
// the ST7796 wants big endian RGB565 and LVGL renders little endian.
static void spi_flush(lv_display_t *disp, const lv_area_t *area, uint8_t *px_map) {
    uint32_t n = (uint32_t)lv_area_get_width(area) * (uint32_t)lv_area_get_height(area);
    lv_draw_sw_rgb565_swap(px_map, n);
    esp_cache_msync(px_map, n * 2, ESP_CACHE_MSYNC_FLAG_DIR_C2M | ESP_CACHE_MSYNC_FLAG_UNALIGNED);
    // flush_ready happens in spi_trans_done when the transfer completes, or
    // here when nothing was sent and nothing will be
    if (!krux_board_blit(area->x1, area->y1, area->x2 + 1, area->y2 + 1, px_map, false)) {
        lv_display_flush_ready(disp);
    }
}

static void lv_tick_cb(void *a) {
    (void)a;
    lv_tick_inc(2);
}

// The panel's own tuning, as Waveshare's factory firmware for this board
// sends it (power control, VCOM and both gamma curves). Two entries of the
// factory table are left out on purpose: MADCTL, because the direction is
// set below through the driver, and COLMOD, which the driver already sends.
static const st7796_lcd_init_cmd_t s_panel_init[] = {
    {0x11, NULL, 0, 120},
    {0xF0, (uint8_t[]) {0xC3}, 1, 0},
    {0xF0, (uint8_t[]) {0x96}, 1, 0},
    {0xB4, (uint8_t[]) {0x01}, 1, 0},
    {0xB7, (uint8_t[]) {0xC6}, 1, 0},
    {0xC0, (uint8_t[]) {0x80, 0x45}, 2, 0},
    {0xC1, (uint8_t[]) {0x13}, 1, 0},
    {0xC2, (uint8_t[]) {0xA7}, 1, 0},
    {0xC5, (uint8_t[]) {0x0A}, 1, 0},
    {0xE8, (uint8_t[]) {0x40, 0x8A, 0x00, 0x00, 0x29, 0x19, 0xA5, 0x33}, 8, 0},
    {0xE0, (uint8_t[]) {0xD0, 0x08, 0x0F, 0x06, 0x06, 0x33, 0x30, 0x33, 0x47, 0x17,
                        0x13, 0x13, 0x2B, 0x31}, 14, 0},
    {0xE1, (uint8_t[]) {0xD0, 0x0A, 0x11, 0x0B, 0x09, 0x07, 0x2F, 0x33, 0x47, 0x38,
                        0x15, 0x16, 0x2C, 0x32}, 14, 0},
    {0xF0, (uint8_t[]) {0x3C}, 1, 0},
    {0xF0, (uint8_t[]) {0x69}, 1, 120},
    {0x21, NULL, 0, 0},
    {0x29, NULL, 0, 0},
};

lv_display_t *krux_board_display_start(void) {
    spi_bus_config_t bus = {.sclk_io_num = LCD_CLK_GPIO, .mosi_io_num = LCD_MOSI_GPIO,
                            .miso_io_num = -1, .quadwp_io_num = -1, .quadhd_io_num = -1,
                            .max_transfer_sz = KRUX_SCREEN_W * KRUX_SCREEN_H * 2};
    ESP_ERROR_CHECK(spi_bus_initialize(LCD_SPI_HOST, &bus, SPI_DMA_CH_AUTO));
    esp_lcd_panel_io_spi_config_t io_cfg = {.dc_gpio_num = LCD_DC_GPIO,
                                            .cs_gpio_num = LCD_CS_GPIO,
                                            .pclk_hz = LCD_PCLK_HZ, .lcd_cmd_bits = 8,
                                            .lcd_param_bits = 8, .spi_mode = LCD_SPI_MODE,
                                            .trans_queue_depth = 10,
                                            .on_color_trans_done = spi_trans_done};
    ESP_ERROR_CHECK(esp_lcd_new_panel_io_spi((esp_lcd_spi_bus_handle_t)LCD_SPI_HOST, &io_cfg,
        &s_io));
    static const st7796_vendor_config_t vendor = {
        .init_cmds = s_panel_init,
        .init_cmds_size = sizeof s_panel_init / sizeof s_panel_init[0],
    };
    esp_lcd_panel_dev_config_t panel_cfg = {.reset_gpio_num = LCD_RST_GPIO,
                                            .rgb_ele_order = LCD_RGB_ELEMENT_ORDER_BGR,
                                            .bits_per_pixel = 16,
                                            .vendor_config = (void *)&vendor};
    ESP_ERROR_CHECK(esp_lcd_new_panel_st7796(s_io, &panel_cfg, &s_panel));
    ESP_ERROR_CHECK(esp_lcd_panel_reset(s_panel));
    ESP_ERROR_CHECK(esp_lcd_panel_init(s_panel));
    ESP_ERROR_CHECK(esp_lcd_panel_invert_color(s_panel, true));
    ESP_ERROR_CHECK(esp_lcd_panel_swap_xy(s_panel, LCD_SWAP_XY));
    ESP_ERROR_CHECK(esp_lcd_panel_mirror(s_panel, LCD_MIRROR_X, LCD_MIRROR_Y));
    ESP_ERROR_CHECK(esp_lcd_panel_disp_on_off(s_panel, true));

    s_issue = xSemaphoreCreateMutex();
    s_cam_done = xSemaphoreCreateBinary();
    // the panel's memory holds noise at power on
    krux_board_panel_black();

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
    // Two partial buffers of 48 lines, about 30 KB each. The SPI driver
    // sends straight from them, so they are internal memory it can use for
    // DMA, made once here and kept.
    size_t bufsz = (size_t)KRUX_SCREEN_W * 48 * 2;
    void *b1 = heap_caps_aligned_alloc(64, bufsz, MALLOC_CAP_DMA | MALLOC_CAP_INTERNAL);
    void *b2 = heap_caps_aligned_alloc(64, bufsz, MALLOC_CAP_DMA | MALLOC_CAP_INTERNAL);
    if (!b1 || !b2) {
        ESP_LOGE(TAG, "display buffers: %u bytes x2 not free in internal memory",
            (unsigned)bufsz);
        abort();
    }
    lv_display_set_buffers(disp, b1, b2, bufsz, LV_DISPLAY_RENDER_MODE_PARTIAL);
    lv_display_set_flush_cb(disp, spi_flush);
    s_disp = disp;
    return disp;
}
