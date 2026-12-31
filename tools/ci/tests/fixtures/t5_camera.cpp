/**
 * @file t5_camera.cpp
 * @brief Exercise the camera wrapper with simulated callbacks.
 * @copyright Copyright (c) 2026 Tuya Inc. All Rights Reserved.
 */

// Exercise the Arduino wrapper with deterministic driver callbacks and time.
#include <atomic>
#include <cassert>
#include <mutex>
#include <thread>
#include <type_traits>
#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <set>

#define PR_DEBUG(...)
#define PR_NOTICE(...)
#define PR_ERR(...)
#define PR_WARN(...)
#define CAMERA_NAME "camera"

using OPERATE_RET         = int;
using MUTEX_HANDLE        = std::mutex *;
using TDL_CAMERA_HANDLE_T = void *;
enum {
    OPRT_OK,
    OPRT_INVALID_PARM,
    OPRT_NOT_SUPPORTED,
    OPRT_MALLOC_FAILED,
    OPRT_COM_ERROR,
    OPRT_TIMEOUT,
    OPRT_NOT_FOUND
};
enum {
    TDL_CAMERA_FMT_YUV422,
    TDL_CAMERA_FMT_JPEG,
    TDL_CAMERA_FMT_H264,
    TDL_CAMERA_FMT_JPEG_YUV422_BOTH,
    TDL_CAMERA_FMT_H264_YUV422_BOTH
};
struct TDL_CAMERA_FRAME_T {
    uint8_t *data;
    uint32_t data_len;
    uint16_t id, width, height;
    bool     is_i_frame, is_complete;
};
struct TDL_CAMERA_DEV_INFO_T {
    int max_width, max_height, max_fps;
};
using Callback = int (*)(void *, TDL_CAMERA_FRAME_T *);
struct TDL_CAMERA_CFG_T {
    int      fps, width, height, out_fmt;
    Callback get_frame_cb, get_encoded_frame_cb;
    struct {
        struct {
            int enable, min_size, max_size;
        } jpeg_cfg;
        struct {
            int enable, init_qp, i_min_qp, i_max_qp, p_min_qp, p_max_qp, i_block_bits, p_block_bits;
        } h264_cfg;
    } encoded_quality;
};

static TDL_CAMERA_CFG_T       driver;
static std::atomic<uint32_t>  now{0};
static std::atomic<bool>      holdCopy{false}, copying{false}, holdRead{false}, waiting{false};
static int                    opens, closes, closeStatus, openStatus;
static bool                   callbackDuringClose;
static bool                   rejectAllocation;
static std::set<const void *> allocations;
void                         *tal_psram_malloc(size_t size)
{
    if (holdCopy) {
        copying = true;
        while (holdCopy)
            std::this_thread::yield();
    }
    if (rejectAllocation)
        return nullptr;
    auto data = malloc(size);
    assert(allocations.insert(data).second);
    return data;
}
void tal_psram_free(void *data)
{
    assert(allocations.erase(data) == 1);
    free(data);
}
int tal_mutex_create_init(MUTEX_HANDLE *m)
{
    *m = new std::mutex;
    return OPRT_OK;
}
int tal_mutex_lock(MUTEX_HANDLE m)
{
    m->lock();
    return OPRT_OK;
}
void tal_mutex_unlock(MUTEX_HANDLE m)
{
    m->unlock();
}
void tal_mutex_release(MUTEX_HANDLE m)
{
    delete m;
}
uint32_t tal_system_get_millisecond()
{
    return now;
}
void tal_system_sleep(uint32_t ms)
{
    if (holdRead) {
        waiting = true;
        while (holdRead)
            std::this_thread::yield();
    }
    now += ms;
}
void *tdl_camera_find_dev(char *)
{
    return &driver;
}
int tdl_camera_dev_get_info(void *, TDL_CAMERA_DEV_INFO_T *caps)
{
    *caps = {640, 480, 30};
    return OPRT_OK;
}
int tdl_camera_dev_open(void *, TDL_CAMERA_CFG_T *cfg)
{
    ++opens;
    if (openStatus)
        return openStatus;
    driver = *cfg;
    return OPRT_OK;
}
int tdl_camera_dev_close(void *handle)
{
    ++closes;
    assert(handle == &driver);
    if (callbackDuringClose) {
        uint8_t            data = 11;
        TDL_CAMERA_FRAME_T frame{&data, 1, 1, 480, 480, false, true};
        assert(driver.get_frame_cb(handle, &frame) != OPRT_OK);
    }
    return closeStatus;
}

static bool    rollbackFailed;
extern "C" int tuya_arduino_camera_open(void *handle, TDL_CAMERA_CFG_T *cfg, void **retry)
{
    *retry = rollbackFailed ? handle : nullptr;
    return tdl_camera_dev_open(handle, cfg);
}

#include "dvpCamera.cpp"

int main()
{
    Camera camera;
    assert(camera.begin(CameraResolution::RES_640X480, 15, CameraFormat::JPEG_YUV422) == OPRT_OK);
    Camera second;
    assert(second.begin() == OPRT_COM_ERROR);
    CameraFrame raw{}, jpeg{};
    assert(camera.getFrame(raw, CameraFormat::YUV422, 0) == OPRT_TIMEOUT && now == 0);
    assert(camera.getFrame(raw, CameraFormat::JPEG, 17) == OPRT_TIMEOUT && now == 17);
    assert(camera.getFrame(raw, CameraFormat::H264) == OPRT_NOT_SUPPORTED);
    uint8_t            value = 42;
    TDL_CAMERA_FRAME_T frame{&value, 1, 9, 640, 480, true, true};
    assert(driver.get_frame_cb(&driver, &frame) == OPRT_OK);
    assert(camera.getFrame(raw, CameraFormat::YUV422, 0) == OPRT_OK);
    assert(raw.id == 9 && raw.width == 640 && raw.height == 480);
    for (value = 1; value <= 3; ++value) {
        assert(driver.get_frame_cb(&driver, &frame) == OPRT_OK);
        assert(driver.get_encoded_frame_cb(&driver, &frame) == OPRT_OK);
        assert(camera.getFrame(jpeg, CameraFormat::JPEG, 0) == OPRT_OK);
        assert(allocations.count(raw.data) && *raw.data == 42);
        assert(*jpeg.data == value);
    }
    assert(camera.getFrame(raw, CameraFormat::YUV422, 0) == OPRT_OK && *raw.data == 3);
    rejectAllocation = true;
    assert(driver.get_frame_cb(&driver, &frame) == OPRT_MALLOC_FAILED);
    assert(camera.getFrame(raw, CameraFormat::YUV422, 0) == OPRT_TIMEOUT);
    assert(*raw.data == 3 && *jpeg.data == 3);
    static_assert(!std::is_copy_constructible<Camera>::value, "unique camera owner");
    assert(second.end() == OPRT_OK && closes == 0);
    callbackDuringClose = true;
    assert(camera.end() == OPRT_OK && closes == 1);
    assert(!camera.isInitialized() && !camera.getWidth());
    assert(camera.end() == OPRT_OK && closes == 1);
    assert(driver.get_encoded_frame_cb(&driver, &frame) != OPRT_OK);
    assert(allocations.empty());
    rejectAllocation = false;
    assert(second.begin() == OPRT_OK);

    // A worker is inside cacheFrame holding the frame lock as close starts.
    holdCopy = true;
    std::thread worker([&] { assert(driver.get_frame_cb(&driver, &frame) == OPRT_OK); });
    while (!copying)
        std::this_thread::yield();
    std::atomic<bool> closing{false};
    std::thread       closer([&] {
        closing = true;
        assert(second.end() == OPRT_OK);
    });
    while (!closing)
        std::this_thread::yield();
    holdCopy = false;
    worker.join();
    closer.join();
    assert(allocations.empty() && !second.isInitialized());

    // A sleeping reader must not consume data from a new session of the same object.
    assert(camera.begin() == OPRT_OK);
    holdRead = true;
    std::thread reader([&] { assert(camera.getFrame(raw, CameraFormat::YUV422) == OPRT_COM_ERROR); });
    while (!waiting)
        std::this_thread::yield();
    assert(camera.end() == OPRT_OK && camera.begin() == OPRT_OK);
    assert(driver.get_frame_cb(&driver, &frame) == OPRT_OK);
    holdRead = false;
    reader.join();
    assert(camera.getFrame(raw, CameraFormat::YUV422, 0) == OPRT_OK);

    closeStatus = OPRT_NOT_SUPPORTED;
    assert(camera.end() == OPRT_NOT_SUPPORTED && !camera.isInitialized());
    assert(driver.get_frame_cb(&driver, &frame) != OPRT_OK);
    assert(allocations.empty());
    const int beforeRetry = opens;
    assert(second.begin() == OPRT_NOT_SUPPORTED && opens == beforeRetry);
    closeStatus = OPRT_OK;
    assert(camera.end() == OPRT_OK);
    openStatus = OPRT_COM_ERROR;
    assert(second.begin() == OPRT_COM_ERROR && !second.isInitialized());
    const int prior = closes;
    assert(second.end() == OPRT_OK && closes == prior); // Rejected or already rolled back.
    rollbackFailed = true;
    closeStatus    = OPRT_TIMEOUT;
    assert(second.begin() == OPRT_COM_ERROR);
    assert(second.end() == OPRT_TIMEOUT && closes == prior + 1);
    closeStatus = OPRT_OK;
    assert(second.end() == OPRT_OK && closes == prior + 2);
    {
        Camera failed;
        assert(failed.begin() == OPRT_COM_ERROR);
    }
    assert(closes == prior + 3);
    rollbackFailed = false;
    openStatus     = OPRT_OK;
    for (int i = 0; i < 100; ++i) {
        {
            Camera local;
            assert(local.begin() == OPRT_OK);
            assert(driver.get_frame_cb(&driver, &frame) == OPRT_OK);
        }
        assert(driver.get_frame_cb(&driver, &frame) != OPRT_OK);
        assert(allocations.empty());
    }
}
