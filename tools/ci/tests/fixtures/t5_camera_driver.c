/**
 * @file t5_camera_driver.c
 * @brief Exercise the patched camera driver without physical hardware.
 * @copyright Copyright (c) 2026 Tuya Inc. All Rights Reserved.
 */

// Compile the exact patched SDK files with the vendor headers during T5 packaging.
// Drive the two workers deterministically without a T5 scheduler or a physical DVP.
#include <assert.h>
#include <stdlib.h>
#include "tal_api.h"
#include "tdl_camera_manage.h"
#include "tdl_camera_driver.h"
#include "tdd_camera_dvp.h"
#include "tkl_dvp.h"
#include "tkl_gpio.h"

static int      start_error, running, stop_error, drop, stall, delivered, buffers, fail_after = -1;
static uint32_t now;

#define tal_log_print_secure(...)                ((void)0)
#define tal_thread_create_and_start(handle, ...) (*(handle) = (void *)1, OPRT_OK)
#define tal_queue_create_init(handle, ...)       (*(handle) = (void *)(handle), OPRT_OK)
#define tal_queue_fetch(queue, msg, timeout)                                                                           \
    do {                                                                                                               \
        if (!fetch_one(queue, msg))                                                                                    \
            return;                                                                                                    \
    } while (0)
#define tkl_dvp_frame_assign_cb_register(cb) ((void)(cb))
#define tkl_dvp_frame_post_cb_register(cb)   ((void)(cb))
#define tdd_dvp_i2c_init(cfg)                OPRT_OK
#define tkl_gpio_init(pin, cfg)              OPRT_OK
#define tkl_gpio_write(pin, level)           OPRT_OK
static int fetch_one(QUEUE_HANDLE queue, void *msg);

#include "tdl_camera_manage.c"
#include "tdd_camera_dvp.c"

void *tal_malloc(size_t n)
{
    return calloc(1, n);
}
void tal_free(void *p)
{
    free(p);
}
void *tal_psram_malloc(size_t n)
{
    if (fail_after == 0)
        return NULL;
    if (fail_after > 0)
        --fail_after;
    ++buffers;
    return malloc(n);
}
void tal_psram_free(void *p)
{
    --buffers;
    free(p);
}
uint32_t tal_system_enter_critical(void)
{
    return 0;
}
void       tal_system_exit_critical(uint32_t mask) {}
SYS_TIME_T tal_system_get_millisecond(void)
{
    return now;
}
int tuya_list_empty(P_LIST_HEAD head)
{
    return head->next == head;
}
void tuya_list_add(P_LIST_HEAD node, P_LIST_HEAD head)
{
    node->next       = head->next;
    node->prev       = head;
    head->next->prev = node;
    head->next       = node;
}
void tuya_list_add_tail(P_LIST_HEAD node, P_LIST_HEAD head)
{
    tuya_list_add(node, head->prev);
}
void tuya_list_del(P_LIST_HEAD node)
{
    node->prev->next = node->next;
    node->next->prev = node->prev;
}
OPERATE_RET tkl_dvp_init(TUYA_DVP_CFG_T *cfg, UINT32_T clk)
{
    assert(!running);
    running = 1;
    return start_error ? OPRT_COM_ERROR : OPRT_OK;
}
OPERATE_RET tkl_dvp_deinit(void)
{
    assert(running);
    if (stop_error)
        return OPRT_COM_ERROR;
    running = 0;
    return OPRT_OK;
}

static CAMERA_MSG_T  slots[2];
static CAMERA_MSG_T *slot(QUEUE_HANDLE queue)
{
    return &slots[queue == sg_camera_manage.raw_frame_queue ? 0 : 1];
}
OPERATE_RET tal_queue_post(QUEUE_HANDLE queue, void *msg, uint32_t timeout)
{
    if (drop)
        return OPRT_COM_ERROR;
    assert(!slot(queue)->dev);
    *slot(queue) = *(CAMERA_MSG_T *)msg;
    return OPRT_OK;
}
static int fetch_one(QUEUE_HANDLE queue, void *msg)
{
    if (!slot(queue)->dev)
        return 0;
    *(CAMERA_MSG_T *)msg = *slot(queue);
    slot(queue)->dev     = NULL;
    return 1;
}
void tal_system_sleep(uint32_t ms)
{
    now += ms;
    if (!stall) {
        __raw_flow_task(NULL);
        __encoded_flow_task(NULL);
    }
}
static OPERATE_RET receive(TDL_CAMERA_HANDLE_T h, TDL_CAMERA_FRAME_T *frame)
{
    ++delivered;
    return OPRT_OK;
}
static OPERATE_RET post(TUYA_FRAME_FMT_E fmt)
{
    TUYA_DVP_FRAME_MANAGE_T *frame = __tdd_dvp_frame_manage_malloc(fmt);
    assert(frame);
    return __tdd_dvp_frame_post_handler(frame);
}

static OPERATE_RET sensor_init(DVP_I2C_CFG_T *i2c, void *arg)
{
    if (!stall)
        return OPRT_OK;
    // The sensor fails after DVP starts and queues its first frame.
    assert(running && post(TUYA_FRAME_FMT_YUV422) == OPRT_OK);
    return OPRT_COM_ERROR;
}

int main(void)
{
    TDD_DVP_SR_CFG_T   sensor = {0};
    TDD_DVP_SR_INTFS_T ops    = {.init = sensor_init};
    sensor.usr_cfg.pwr.pin    = TUYA_GPIO_NUM_MAX;
    assert(tdl_camera_dvp_device_register("cam", &sensor, &ops) == OPRT_OK);
    TDL_CAMERA_HANDLE_T h   = tdl_camera_find_dev("cam");
    TDL_CAMERA_CFG_T    cfg = {.width                = 32,
                               .height               = 32,
                               .fps                  = 15,
                               .out_fmt              = TDL_CAMERA_FMT_JPEG_YUV422_BOTH,
                               .get_frame_cb         = receive,
                               .get_encoded_frame_cb = receive};

    fail_after = 3;
    assert(tdl_camera_dev_open(h, &cfg) == OPRT_MALLOC_FAILED && !buffers && !running);
    fail_after                = -1;
    TDL_CAMERA_HANDLE_T retry = NULL;
    start_error = stop_error = 1;
    assert(tuya_arduino_camera_open(h, &cfg, &retry) == OPRT_COM_ERROR);
    assert(retry == h && running && buffers == 10);
    stop_error = 0;
    assert(tdl_camera_dev_close(retry) == OPRT_OK && !running && !buffers);
    assert(tuya_arduino_camera_open(h, &cfg, &retry) == OPRT_COM_ERROR);
    assert(!retry && !running && !buffers);
    start_error = 0;
    stall       = 1;
    assert(tuya_arduino_camera_open(h, &cfg, &retry) == OPRT_COM_ERROR);
    assert(retry == h && !running && buffers == 10);
    stall = 0;
    assert(tdl_camera_dev_close(retry) == OPRT_OK && !buffers && !delivered);
    for (int i = 0; i < 50; ++i) {
        assert(tdl_camera_dev_open(h, &cfg) == OPRT_OK && running && buffers == 10);
        // An existing SDK user owns this session. No rollback is ours to retry.
        assert(tuya_arduino_camera_open(h, &cfg, &retry) == OPRT_COM_ERROR && !retry);
        drop = 1;
        assert(post(TUYA_FRAME_FMT_YUV422) == OPRT_COM_ERROR);
        drop = 0;
        assert(post(TUYA_FRAME_FMT_YUV422) == OPRT_OK);
        __raw_flow_task(NULL);
        assert(delivered == i + 1);
        assert(post(TUYA_FRAME_FMT_YUV422) == OPRT_OK);
        assert(post(TUYA_FRAME_FMT_JPEG) == OPRT_OK);
        assert(__tdd_dvp_frame_manage_malloc(TUYA_FRAME_FMT_YUV422)); // still held by DMA
        stop_error = 1;
        assert(tdl_camera_dev_close(h) == OPRT_COM_ERROR && running && buffers == 10);
        stop_error = 0;
        stall      = 1;
        assert(tdl_camera_dev_close(h) == OPRT_TIMEOUT && !running && buffers == 10);
        stall = 0;
        assert(tdl_camera_dev_close(h) == OPRT_OK && !buffers && delivered == i + 1);
        assert(tdl_camera_dev_close(h) == OPRT_OK);
    }
    return 0;
}
