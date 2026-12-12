// See krux_camera.h.
#include <fcntl.h>
#include <stdarg.h>
#include <stdio.h>
#include <string.h>
#include <sys/errno.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <unistd.h>

#include "esp_cache.h"
#include "esp_err.h"
#include "esp_video_device.h"
#include "esp_video_init.h"
#include "esp_video_isp_ioctl.h"
#include "linux/videodev2.h"

#include "krux_board.h"
#include "krux_camera.h"
#include "krux_light.h"

// Two buffers: one being filled while the other is read.
#define CAM_BUF_NUM 2

static struct {
    int fd;
    uint8_t *buf[CAM_BUF_NUM];
    size_t buf_len;
    uint32_t w, h;
    bool inited;
    bool streaming;
    bool held;
    struct v4l2_buffer cur;
} s_cam = {.fd = -1};

static char s_err[96];

static bool fail(const char *fmt, ...) {
    va_list ap;
    va_start(ap, fmt);
    vsnprintf(s_err, sizeof s_err, fmt, ap);
    va_end(ap);
    return false;
}

const char *krux_camera_error(void) {
    return s_err;
}

static bool set_control(int fd, uint32_t class, uint32_t id, int32_t value) {
    struct v4l2_ext_control c = {.id = id, .value = value};
    struct v4l2_ext_controls cs = {.ctrl_class = class, .count = 1, .controls = &c};
    return ioctl(fd, VIDIOC_S_EXT_CTRLS, &cs) == 0;
}

#if KRUX_CAMERA_NEEDS_LIGHT
// The sensor takes an exposure in rows and a place in its list of gains,
// and leaves both where they are until told again. krux_light.c decides.
#define MAX_GAINS 256
static krux_light_t s_light;
static int32_t s_gains[MAX_GAINS];

static bool light_init(void) {
    struct v4l2_query_ext_ctrl rows = {.id = V4L2_CID_EXPOSURE}, gain = {.id = V4L2_CID_GAIN};
    if (ioctl(s_cam.fd, VIDIOC_QUERY_EXT_CTRL, &rows) ||
        ioctl(s_cam.fd, VIDIOC_QUERY_EXT_CTRL, &gain)) {
        return fail("no exposure control");
    }
    int n = 0;
    for (int64_t i = gain.minimum; i <= gain.maximum && n < MAX_GAINS; i++) {
        struct v4l2_querymenu m = {.id = V4L2_CID_GAIN, .index = i};
        if (ioctl(s_cam.fd, VIDIOC_QUERYMENU, &m)) {
            break;
        }
        s_gains[n++] = (int32_t)m.value;
    }
    if (n == 0 || gain.minimum != 0 || s_gains[0] <= 0) {
        return fail("no list of gains");
    }
    krux_light_init(&s_light, rows.minimum, rows.maximum, s_gains, n);
    return true;
}

static bool light_set(void) {
    int isp = open(ESP_VIDEO_ISP1_DEVICE_NAME, O_RDWR);
    if (isp < 0) {
        return fail("no image processor device");
    }
    bool ok = set_control(s_cam.fd, V4L2_CID_CAMERA_CLASS, V4L2_CID_EXPOSURE, s_light.lines) &&
        set_control(s_cam.fd, V4L2_CID_USER_CLASS, V4L2_CID_GAIN, s_light.gain) &&
        set_control(isp, V4L2_CID_USER_CLASS, V4L2_CID_RED_BALANCE,
        (int32_t)(s_light.red * V4L2_CID_RED_BALANCE_DEN)) &&
        set_control(isp, V4L2_CID_USER_CLASS, V4L2_CID_BLUE_BALANCE,
        (int32_t)(s_light.blue * V4L2_CID_BLUE_BALANCE_DEN));
    close(isp);
    return ok ? true : fail("set light failed");
}
#endif

static bool cam_init(i2c_master_bus_handle_t bus) {
    if (!bus) {
        return fail("no I2C bus");
    }
    // the sensor's control lines share the touch controller's I2C bus
    esp_video_init_csi_config_t csi = {
        .sccb_config = {.init_sccb = false, .i2c_handle = bus, .freq = 100000},
        .reset_pin = -1,
        .pwdn_pin = -1,
    };
    esp_video_init_config_t cfg = {.csi = &csi};
    esp_err_t err = esp_video_init(&cfg);
    if (err != ESP_OK) {
        return fail("init %s", esp_err_to_name(err));
    }
    s_cam.fd = open(ESP_VIDEO_MIPI_CSI_DEVICE_NAME, O_RDWR);
    if (s_cam.fd < 0) {
        return fail("open %s", strerror(errno));
    }
    struct v4l2_format f = {.type = V4L2_BUF_TYPE_VIDEO_CAPTURE};
    if (ioctl(s_cam.fd, VIDIOC_G_FMT, &f)) {
        return fail("G_FMT failed");
    }
    s_cam.w = f.fmt.pix.width;
    s_cam.h = f.fmt.pix.height;
    if (f.fmt.pix.pixelformat != V4L2_PIX_FMT_RGB565) {
        f.fmt.pix.pixelformat = V4L2_PIX_FMT_RGB565;
        if (ioctl(s_cam.fd, VIDIOC_S_FMT, &f)) {
            return fail("S_FMT failed");
        }
    }
    struct v4l2_requestbuffers req = {.count = CAM_BUF_NUM,
                                      .type = V4L2_BUF_TYPE_VIDEO_CAPTURE,
                                      .memory = V4L2_MEMORY_MMAP};
    if (ioctl(s_cam.fd, VIDIOC_REQBUFS, &req)) {
        return fail("REQBUFS failed");
    }
    for (int i = 0; i < CAM_BUF_NUM; i++) {
        struct v4l2_buffer b = {.type = V4L2_BUF_TYPE_VIDEO_CAPTURE,
                                .memory = V4L2_MEMORY_MMAP, .index = i};
        if (ioctl(s_cam.fd, VIDIOC_QUERYBUF, &b)) {
            return fail("QUERYBUF failed");
        }
        s_cam.buf[i] = mmap(NULL, b.length, PROT_READ | PROT_WRITE, MAP_SHARED, s_cam.fd,
            b.m.offset);
        if (s_cam.buf[i] == MAP_FAILED) {
            return fail("mmap failed");
        }
        s_cam.buf_len = b.length;
    }
    if ((size_t)s_cam.w * s_cam.h * 2 > s_cam.buf_len) {
        return fail("frame %ux%u does not fit its buffer", (unsigned)s_cam.w,
            (unsigned)s_cam.h);
    }
#if KRUX_CAMERA_NEEDS_LIGHT
    if (!light_init()) {
        return false;
    }
#endif
    s_cam.inited = true;
    return true;
}

static bool prime_buffers(void) {
    for (int i = 0; i < CAM_BUF_NUM; i++) {
        struct v4l2_buffer b = {.type = V4L2_BUF_TYPE_VIDEO_CAPTURE,
                                .memory = V4L2_MEMORY_MMAP, .index = i,
                                .length = s_cam.buf_len};
        if (ioctl(s_cam.fd, VIDIOC_QBUF, &b)) {
            return false;
        }
    }
    return true;
}

bool krux_camera_start(i2c_master_bus_handle_t bus) {
    s_err[0] = '\0';
    if (!s_cam.inited && !cam_init(bus)) {
        return false;
    }
    if (s_cam.streaming) {
        return true;
    }
    int type = V4L2_BUF_TYPE_VIDEO_CAPTURE;
    if (!prime_buffers()) {
        // a buffer left queued by an earlier run: stop cleanly and retry once
        ioctl(s_cam.fd, VIDIOC_STREAMOFF, &type);
        if (!prime_buffers()) {
            return fail("QBUF failed");
        }
    }
    if (ioctl(s_cam.fd, VIDIOC_STREAMON, &type)) {
        return fail("STREAMON %s", strerror(errno));
    }
    s_cam.streaming = true;
    s_cam.held = false;
    return true;
}

bool krux_camera_grab(const uint8_t **px, uint32_t *w, uint32_t *h) {
    if (!s_cam.streaming) {
        return fail("not started");
    }
    if (s_cam.held) {
        return fail("the last frame was not released");
    }
    for (int tries = 0; tries < 50; tries++) {
        struct v4l2_buffer b = {.type = V4L2_BUF_TYPE_VIDEO_CAPTURE,
                                .memory = V4L2_MEMORY_MMAP};
        if (ioctl(s_cam.fd, VIDIOC_DQBUF, &b)) {
            if (errno == ETIMEDOUT || errno == EPERM) {
                continue;
            }
            return fail("DQBUF %s", strerror(errno));
        }
        s_cam.cur = b;
        s_cam.held = true;
        if (b.index >= CAM_BUF_NUM || !(b.flags & V4L2_BUF_FLAG_DONE)) {
            krux_camera_release();
            continue;
        }
        // the frame was written behind the cache's back
        esp_cache_msync(s_cam.buf[b.index], s_cam.buf_len, ESP_CACHE_MSYNC_FLAG_DIR_M2C);
#if KRUX_CAMERA_NEEDS_LIGHT
        // a change that could not be set is worked out again from the next
        // frames, and never a reason to lose this one
        if (krux_light_frame(&s_light, (const uint16_t *)s_cam.buf[b.index], s_cam.w, s_cam.h)) {
            light_set();
        }
#endif
        *px = s_cam.buf[b.index];
        *w = s_cam.w;
        *h = s_cam.h;
        return true;
    }
    return fail("no frame arrived");
}

void krux_camera_release(void) {
    if (!s_cam.held) {
        return;
    }
    s_cam.held = false;
    // never queue again after a stop, it would poison the next start
    if (s_cam.streaming) {
        ioctl(s_cam.fd, VIDIOC_QBUF, &s_cam.cur);
    }
}

void krux_camera_stop(void) {
    if (!s_cam.streaming) {
        return;
    }
    s_cam.streaming = false;
    s_cam.held = false;
    int type = V4L2_BUF_TYPE_VIDEO_CAPTURE;
    ioctl(s_cam.fd, VIDIOC_STREAMOFF, &type);
}

// x steps of 16 ending at 255 are what the image processor accepts.
static const uint8_t s_gamma_y[ISP_GAMMA_CURVE_POINTS_NUM] = {
    72, 99, 119, 136, 151, 164, 175, 186,
    197, 206, 215, 224, 232, 240, 248, 255
};

bool krux_camera_gamma(bool on) {
    int fd = open(ESP_VIDEO_ISP1_DEVICE_NAME, O_RDWR);
    if (fd < 0) {
        return fail("no image processor device");
    }
    esp_video_isp_gamma_t g = {.enable = on};
    for (int i = 0; i < ISP_GAMMA_CURVE_POINTS_NUM; i++) {
        g.points[i].x = i == ISP_GAMMA_CURVE_POINTS_NUM - 1 ? 255 : 16 * (i + 1);
        g.points[i].y = s_gamma_y[i];
    }
    struct v4l2_ext_control c = {.id = V4L2_CID_USER_ESP_ISP_GAMMA, .p_u8 = (uint8_t *)&g};
    struct v4l2_ext_controls cs = {.ctrl_class = V4L2_CID_USER_CLASS, .count = 1,
                                   .controls = &c};
    int err = ioctl(fd, VIDIOC_S_EXT_CTRLS, &cs);
    close(fd);
#if KRUX_CAMERA_NEEDS_LIGHT
    krux_light_curve(&s_light, on ? s_gamma_y : NULL);
#endif
    return err == 0 ? true : fail("set gamma failed");
}

bool krux_camera_light(int level) {
#if KRUX_CAMERA_NEEDS_LIGHT
    krux_light_level(&s_light, level);
    return light_set();
#else
    // The OV5647's driver takes the exposure control as the sensor's own
    // auto exposure target, not as a time.
    return set_control(s_cam.fd, V4L2_CID_CAMERA_CLASS, V4L2_CID_EXPOSURE, level) ?
        true : fail("set light failed");
#endif
}

bool krux_camera_running(void) {
    return s_cam.streaming;
}
