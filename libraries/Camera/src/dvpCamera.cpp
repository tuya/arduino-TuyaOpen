/**
 * @file dvpCamera.cpp
 * @brief Arduino Camera class implementation for Tuya Open platform
 * @version 1.0
 * @copyright Copyright (c) 2021-2026 Tuya Inc. All Rights Reserved.
 */

#include "dvpCamera.h"
#include <initializer_list>

#include "tdl_camera_manage.h"
#include "tdl_camera_driver.h"

// The paired T5 vendor reports incomplete rollback separately from the open error.
extern "C" OPERATE_RET tuya_arduino_camera_open(TDL_CAMERA_HANDLE_T, TDL_CAMERA_CFG_T *, TDL_CAMERA_HANDLE_T *);

namespace
{
// T5 has a single DVP receiver. Neither the locks nor callback state belong to
// a sketch object: the SDK can call us even after an unsuccessful close.
struct CameraImpl {
    Camera             *owner;
    TDL_CAMERA_HANDLE_T cameraHandle;
    uint32_t            generation;
    uint16_t            width;
    uint16_t            height;
    uint16_t            fps;
    CameraFormat        format;

    // Frame buffers for caching
    struct FrameBuffer {
        uint8_t *data;
        uint8_t *delivered; // Owned until the next successful read of this stream.
        uint32_t dataLen;
        uint16_t frameId;
        uint16_t width;
        uint16_t height;
        bool     isIFrame;
        bool     isComplete;
        bool     ready;
    };

    FrameBuffer rawFrame;
    FrameBuffer encodedFrame;
};

CameraImpl          session{};
MUTEX_HANDLE        controlMutex = nullptr;
MUTEX_HANDLE        frameMutex   = nullptr;
TDL_CAMERA_HANDLE_T pendingClose = nullptr; // Protected by controlMutex.

// T5 builds with -fno-threadsafe-statics. Publish each process-wide mutex once.
OPERATE_RET ensureMutex(MUTEX_HANDLE &slot)
{
    if (__atomic_load_n(&slot, __ATOMIC_ACQUIRE))
        return OPRT_OK;
    MUTEX_HANDLE created = nullptr;
    OPERATE_RET  rt      = tal_mutex_create_init(&created);
    if (rt != OPRT_OK)
        return rt;
    MUTEX_HANDLE empty = nullptr;
    if (!__atomic_compare_exchange_n(&slot, &empty, created, false, __ATOMIC_RELEASE, __ATOMIC_RELAXED))
        tal_mutex_release(created);
    return OPRT_OK;
}

class Lock
{
    MUTEX_HANDLE handle;

public:
    explicit Lock(MUTEX_HANDLE &slot) : handle(__atomic_load_n(&slot, __ATOMIC_ACQUIRE))
    {
        if (handle && tal_mutex_lock(handle) != OPRT_OK)
            handle = nullptr;
    }
    ~Lock()
    {
        if (handle)
            tal_mutex_unlock(handle);
    }
    explicit operator bool() const { return handle != nullptr; }
    Lock(const Lock &)            = delete;
    Lock &operator=(const Lock &) = delete;
};

// Keep pending and delivered frames separate. The SDK calls from worker tasks.
OPERATE_RET cacheFrame(TDL_CAMERA_HANDLE_T handle, TDL_CAMERA_FRAME_T *frame, bool encoded)
{
    Lock lock(frameMutex);
    if (!lock || !session.owner || handle != session.cameraHandle || !frame || !frame->data || !frame->data_len)
        return OPRT_INVALID_PARM;
    auto &pending = encoded ? session.encodedFrame : session.rawFrame;
    if (pending.data)
        tal_psram_free(pending.data);
    pending.data  = static_cast<uint8_t *>(tal_psram_malloc(frame->data_len));
    pending.ready = pending.data != nullptr;
    if (!pending.ready) {
        return OPRT_MALLOC_FAILED;
    }
    memcpy(pending.data, frame->data, frame->data_len);
    pending.dataLen    = frame->data_len;
    pending.frameId    = frame->id;
    pending.width      = frame->width;
    pending.height     = frame->height;
    pending.isIFrame   = frame->is_i_frame;
    pending.isComplete = frame->is_complete;
    return OPRT_OK;
}

OPERATE_RET rawFrameCallback(TDL_CAMERA_HANDLE_T handle, TDL_CAMERA_FRAME_T *frame)
{
    return cacheFrame(handle, frame, false);
}

OPERATE_RET encodedFrameCallback(TDL_CAMERA_HANDLE_T handle, TDL_CAMERA_FRAME_T *frame)
{
    return cacheFrame(handle, frame, true);
}

// Never hold the frame lock while the driver waits for queued callbacks.
OPERATE_RET finishClose()
{
    if (!pendingClose)
        return OPRT_OK;
    OPERATE_RET rt = tdl_camera_dev_close(pendingClose);
    if (rt == OPRT_OK)
        pendingClose = nullptr;
    else
        PR_ERR("Camera stop failed (%d), retry before opening another session", rt);
    return rt;
}
} // namespace

Camera::Camera() = default;

Camera::~Camera()
{
    end();
}

OPERATE_RET Camera::begin()
{
    return begin(CameraResolution::RES_480X480, 15, CameraFormat::YUV422, EncodingQuality::MEDIUM);
}

OPERATE_RET Camera::begin(CameraResolution resolution, uint16_t fps, CameraFormat format, EncodingQuality quality)
{
#if defined(TUYA_HAS_CAMERA) && !TUYA_HAS_CAMERA
    return OPRT_NOT_SUPPORTED;
#endif
    OPERATE_RET rt = ensureMutex(controlMutex);
    if (rt != OPRT_OK)
        return rt;
    Lock control(controlMutex);
    if (!control)
        return OPRT_COM_ERROR;
    if (session.owner)
        return session.owner == this ? OPRT_OK : OPRT_COM_ERROR;
    rt = finishClose();
    if (rt != OPRT_OK)
        return rt;
    rt = ensureMutex(frameMutex);
    if (rt != OPRT_OK)
        return rt;

    // Map resolution to width and height
    uint16_t width, height;
    switch (resolution) {
    case CameraResolution::RES_240X240:
        width  = 240;
        height = 240;
        break;
    case CameraResolution::RES_480X480:
        width  = 480;
        height = 480;
        break;
    case CameraResolution::RES_640X480:
        width  = 640;
        height = 480;
        break;
    case CameraResolution::RES_800X480:
        width  = 800;
        height = 480;
        break;
    case CameraResolution::RES_864X480:
        width  = 864;
        height = 480;
        break;
    case CameraResolution::RES_1280X720:
        width  = 1280;
        height = 720;
        break;
    default:
        width  = 480;
        height = 480;
        break;
    }

    static char camera_name[] = CAMERA_NAME;
    auto        handle        = tdl_camera_find_dev(camera_name);
    if (!handle)
        return OPRT_NOT_FOUND;
    TDL_CAMERA_DEV_INFO_T devInfo;
    rt = tdl_camera_dev_get_info(handle, &devInfo);
    if (rt != OPRT_OK)
        return rt;
    if (width > devInfo.max_width || height > devInfo.max_height || fps > devInfo.max_fps)
        return OPRT_INVALID_PARM;

    // Configure camera
    TDL_CAMERA_CFG_T config;
    memset(&config, 0, sizeof(TDL_CAMERA_CFG_T));
    config.fps    = fps;
    config.width  = width;
    config.height = height;

    // Configure encoding quality for JPEG/H264
    if (format == CameraFormat::JPEG || format == CameraFormat::H264 || format == CameraFormat::JPEG_YUV422 ||
        format == CameraFormat::H264_YUV422) {

        // Configure JPEG quality
        if (format == CameraFormat::JPEG || format == CameraFormat::JPEG_YUV422) {
            config.encoded_quality.jpeg_cfg.enable = 1;
            switch (quality) {
            case EncodingQuality::LOW:
                config.encoded_quality.jpeg_cfg.max_size = 20; // 20KB
                config.encoded_quality.jpeg_cfg.min_size = 10; // 10KB
                break;
            case EncodingQuality::MEDIUM:
                config.encoded_quality.jpeg_cfg.max_size = 50; // 50KB
                config.encoded_quality.jpeg_cfg.min_size = 20; // 20KB
                break;
            case EncodingQuality::HIGH:
                config.encoded_quality.jpeg_cfg.max_size = 200; // 200KB
                config.encoded_quality.jpeg_cfg.min_size = 40;  // 40KB
                break;
            }
        }

        // Configure H264 quality
        if (format == CameraFormat::H264 || format == CameraFormat::H264_YUV422) {
            config.encoded_quality.h264_cfg.enable = 1;
            switch (quality) {
            case EncodingQuality::LOW:
                config.encoded_quality.h264_cfg.init_qp      = 35;
                config.encoded_quality.h264_cfg.i_min_qp     = 20;
                config.encoded_quality.h264_cfg.i_max_qp     = 45;
                config.encoded_quality.h264_cfg.p_min_qp     = 20;
                config.encoded_quality.h264_cfg.p_max_qp     = 45;
                config.encoded_quality.h264_cfg.i_block_bits = 100;
                config.encoded_quality.h264_cfg.p_block_bits = 80;
                break;
            case EncodingQuality::MEDIUM:
                config.encoded_quality.h264_cfg.init_qp      = 28;
                config.encoded_quality.h264_cfg.i_min_qp     = 15;
                config.encoded_quality.h264_cfg.i_max_qp     = 38;
                config.encoded_quality.h264_cfg.p_min_qp     = 15;
                config.encoded_quality.h264_cfg.p_max_qp     = 38;
                config.encoded_quality.h264_cfg.i_block_bits = 150;
                config.encoded_quality.h264_cfg.p_block_bits = 120;
                break;
            case EncodingQuality::HIGH:
                config.encoded_quality.h264_cfg.init_qp      = 22;
                config.encoded_quality.h264_cfg.i_min_qp     = 10;
                config.encoded_quality.h264_cfg.i_max_qp     = 32;
                config.encoded_quality.h264_cfg.p_min_qp     = 10;
                config.encoded_quality.h264_cfg.p_max_qp     = 32;
                config.encoded_quality.h264_cfg.i_block_bits = 200;
                config.encoded_quality.h264_cfg.p_block_bits = 160;
                break;
            }
        }
    }

    // Map CameraFormat to TDL format
    switch (format) {
    case CameraFormat::YUV422:
        config.out_fmt              = TDL_CAMERA_FMT_YUV422;
        config.get_frame_cb         = rawFrameCallback;
        config.get_encoded_frame_cb = nullptr;
        break;
    case CameraFormat::JPEG:
        config.out_fmt              = TDL_CAMERA_FMT_JPEG;
        config.get_frame_cb         = nullptr;
        config.get_encoded_frame_cb = encodedFrameCallback;
        break;
    case CameraFormat::H264:
        config.out_fmt              = TDL_CAMERA_FMT_H264;
        config.get_frame_cb         = nullptr;
        config.get_encoded_frame_cb = encodedFrameCallback;
        break;
    case CameraFormat::JPEG_YUV422:
        config.out_fmt              = TDL_CAMERA_FMT_JPEG_YUV422_BOTH;
        config.get_frame_cb         = rawFrameCallback;
        config.get_encoded_frame_cb = encodedFrameCallback;
        break;
    case CameraFormat::H264_YUV422:
        config.out_fmt              = TDL_CAMERA_FMT_H264_YUV422_BOTH;
        config.get_frame_cb         = rawFrameCallback;
        config.get_encoded_frame_cb = encodedFrameCallback;
        break;
    default:
        config.out_fmt              = TDL_CAMERA_FMT_YUV422;
        config.get_frame_cb         = rawFrameCallback;
        config.get_encoded_frame_cb = nullptr;
        break;
    }

    rt = tuya_arduino_camera_open(handle, &config, &pendingClose);
    if (rt != OPRT_OK)
        return rt;

    Lock frames(frameMutex);
    if (!frames) {
        pendingClose = handle;
        finishClose();
        return OPRT_COM_ERROR;
    }
    session.cameraHandle = handle;
    session.width        = width;
    session.height       = height;
    session.fps          = fps;
    session.format       = format;
    ++session.generation;
    session.owner = this;
    return OPRT_OK;
}

OPERATE_RET Camera::end()
{
    if (!__atomic_load_n(&controlMutex, __ATOMIC_ACQUIRE))
        return OPRT_OK;
    Lock control(controlMutex);
    if (!control)
        return OPRT_COM_ERROR;
    if (!session.owner)
        return finishClose();
    if (session.owner != this)
        return OPRT_OK;

    {
        Lock frames(frameMutex);
        if (!frames)
            return OPRT_COM_ERROR;
        pendingClose         = session.cameraHandle;
        session.owner        = nullptr;
        session.cameraHandle = nullptr;
        for (auto *buffer : {&session.rawFrame, &session.encodedFrame}) {
            if (buffer->data)
                tal_psram_free(buffer->data);
            if (buffer->delivered)
                tal_psram_free(buffer->delivered);
            *buffer = {};
        }
    }
    return finishClose();
}

OPERATE_RET Camera::getFrame(CameraFrame &frame, CameraFormat format, uint32_t timeoutMs)
{
    const uint32_t start = tal_system_get_millisecond();
    uint32_t       generation;
    {
        Lock frames(frameMutex);
        if (!frames || session.owner != this)
            return OPRT_COM_ERROR;
        if (format != CameraFormat::YUV422 && format != CameraFormat::JPEG && format != CameraFormat::H264)
            return OPRT_INVALID_PARM;
        const bool jpegPair = session.format == CameraFormat::JPEG_YUV422;
        const bool h264Pair = session.format == CameraFormat::H264_YUV422;
        const bool raw      = format == CameraFormat::YUV422;
        if (format != session.format && !(jpegPair && (raw || format == CameraFormat::JPEG)) &&
            !(h264Pair && (raw || format == CameraFormat::H264)))
            return OPRT_NOT_SUPPORTED;
        generation = session.generation;
    }
    for (;;) {
        {
            Lock frames(frameMutex);
            if (!frames || session.owner != this || session.generation != generation)
                return OPRT_COM_ERROR;
            auto &buffer = format == CameraFormat::YUV422 ? session.rawFrame : session.encodedFrame;
            if (buffer.ready) {
                if (buffer.delivered)
                    tal_psram_free(buffer.delivered);
                buffer.delivered = buffer.data;
                buffer.data      = nullptr;
                buffer.ready     = false;
                frame.id         = buffer.frameId;
                frame.isIFrame   = buffer.isIFrame;
                frame.isComplete = buffer.isComplete;
                frame.width      = buffer.width;
                frame.height     = buffer.height;
                frame.dataLen    = buffer.dataLen;
                frame.data       = buffer.delivered;
                return OPRT_OK;
            }
        }
        const uint32_t elapsed = tal_system_get_millisecond() - start;
        if (elapsed >= timeoutMs)
            return OPRT_TIMEOUT;
        tal_system_sleep(timeoutMs - elapsed < 10 ? timeoutMs - elapsed : 10);
    }
}

uint16_t Camera::getWidth() const
{
    Lock frames(frameMutex);
    return frames && session.owner == this ? session.width : 0;
}

uint16_t Camera::getHeight() const
{
    Lock frames(frameMutex);
    return frames && session.owner == this ? session.height : 0;
}

uint16_t Camera::getFPS() const
{
    Lock frames(frameMutex);
    return frames && session.owner == this ? session.fps : 0;
}

CameraFormat Camera::getFormat() const
{
    Lock frames(frameMutex);
    return frames && session.owner == this ? session.format : CameraFormat::YUV422;
}

bool Camera::isInitialized() const
{
    Lock frames(frameMutex);
    return frames && session.owner == this;
}
