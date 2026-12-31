/**
 * @file s3_chat_input.c
 * @brief Test PCM upload pacing and buffering with a virtual clock.
 * @copyright Copyright (c) 2026 Tuya Inc. All Rights Reserved.
 */

// Run the SDK sender until it sleeps. Producer sleeps advance a virtual clock.
#include <assert.h>
#include <setjmp.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

typedef unsigned int  UINT_T;
typedef int           OPERATE_RET, INT_T;
typedef bool          BOOL_T;
typedef uint64_t      UINT64_T;
typedef unsigned char BYTE_T;
typedef char          CHAR_T;
typedef void          VOID, VOID_T, *MUTEX_HANDLE, *THREAD_HANDLE;
typedef enum {
    AI_INPUT_IDLE,
    AI_INPUT_START_LAZY,
    AI_INPUT_START,
    AI_INPUT_PROC,
    AI_INPUT_STOPPING,
    AI_INPUT_STOP
} AI_INPUT_STATE_E;
typedef union {
    struct {
        uint64_t timestamp, pts;
    } audio;
    struct {
        uint64_t timestamp;
    } image;
} AI_BIZ_HD_T;
typedef struct {
    char        scode[32];
    unsigned    type, len, total_len;
    AI_BIZ_HD_T biz;
} AI_RINGBUF_HEAD_T;

#define AI_SOLUTION_CODE_LEN 32
#define AI_SESSION_MAX_NUM   1
#define STATIC               static
#define SIZEOF               sizeof
#define Malloc               malloc
#define Free                 free
#define TRUE                 true
#define FALSE                false
enum {
    OPRT_OK,
    OPRT_COM_ERROR,
    OPRT_INVALID_PARM,
    OPRT_RESOURCE_NOT_READY,
    AI_PT_AUDIO,
    AI_PT_IMAGE,
    AI_PT_TEXT,
    THREAD_STATE_RUNNING
};
static int timeouts, starts, ends;
#define PR_ERR(msg, ...)                                                                                               \
    do {                                                                                                               \
        assert(strstr(msg, "stop timeout"));                                                                           \
        ++timeouts;                                                                                                    \
    } while (0)
#define PR_DEBUG(...)
#define PR_WARN(...)
#define TUYA_CALL_ERR_LOG(call) assert((call) == OPRT_OK)

typedef struct {
    unsigned      used, capacity;
    unsigned char data[];
} * Buffer;
typedef Buffer QUEUE_HANDLE, TUYA_RINGBUFF_T;

static int create(Buffer *buf, unsigned capacity)
{
    *buf             = calloc(1, sizeof(**buf) + capacity);
    (*buf)->capacity = capacity;
    return OPRT_OK;
}

static unsigned put(Buffer b, const void *data, unsigned size)
{
    assert(b->used + size <= b->capacity);
    memcpy(b->data + b->used, data, size);
    b->used += size;
    return size;
}

static unsigned get(Buffer b, void *data, unsigned size, bool pop)
{
    if (size > b->used)
        return 0;
    memcpy(data, b->data, size);
    if (pop) {
        b->used -= size;
        memmove(b->data, b->data + size, b->used);
    }
    return size;
}

#define core_queue_create_init(q, size, n) create(q, (size) * (n))
#define core_queue_post(q, s, t)           (put(q, s, sizeof(*s)), OPRT_OK)
#define core_queue_fetch(q, s, t)          (!get(q, s, sizeof(*s), true))
#define core_queue_free                    free
#define tuya_ring_buff_create(n, mode, r)  create(r, n)
#define tuya_ring_buff_free_size_get(r)    ((r)->capacity - (r)->used)
#define tuya_ring_buff_write               put
#define tuya_ring_buff_peek(r, data, n)    get(r, data, n, false)
#define tuya_ring_buff_read(r, data, n)    get(r, data, n, true)
#define tuya_ring_buff_reset(r)            ((r)->used = 0)
#define tuya_ring_buff_free                free
static bool locked;
#define core_mutex_lock(m)                                                                                             \
    do {                                                                                                               \
        assert(!locked);                                                                                               \
        locked = true;                                                                                                 \
    } while (0)
#define core_mutex_unlock(m)                                                                                           \
    do {                                                                                                               \
        assert(locked);                                                                                                \
        locked = false;                                                                                                \
    } while (0)
#define core_mutex_release(m)
#define core_thread_get_state(t) THREAD_STATE_RUNNING
#define core_thread_delete(t)
static bool connected = true;
#define tuya_ai_agent_is_ready() connected
#define tuya_ai_agent_start(s)   (++starts, OPRT_OK)
#define tuya_ai_agent_end(s)     (++ends)
#define tuya_ai_agent_event_s(...)
#define tuya_ai_output_stop(...)
#define tuya_ai_output_alert(...)
static unsigned uploaded;
static int      tuya_ai_agent_upload_stream(char *scode, unsigned type, AI_BIZ_HD_T *biz, char *buf, unsigned len,
                                            unsigned total)
{
    assert(!locked && starts == ends + 1 && type == AI_PT_AUDIO && len == total);
    for (unsigned i = 0; i < len; ++i)
        assert(buf[i] == starts);
    uploaded += len;
    return OPRT_OK;
}

static void core_system_sleep(int ms);
#include "input.c"

static jmp_buf  idle;
static bool     worker;
static unsigned elapsed, blocked_until;
static void     pump(void)
{
    worker = true;
    if (!setjmp(idle))
        __ai_input_thread(NULL);
    worker = false;
}

static void core_system_sleep(int ms)
{
    assert(!locked);
    if (worker)
        longjmp(idle, 1);
    elapsed += ms;
    if (elapsed >= blocked_until)
        pump();
}

static BYTE_T frame[1280];
static void   record(int turn, int count)
{
    memset(frame, turn, sizeof(frame));
    for (int i = 0; i < count; ++i)
        assert(tuya_ai_audio_input_s(NULL, 0, 0, frame, sizeof(frame), sizeof(frame)) == OPRT_OK);
}

int main(void)
{
    ai_input_ctx.mutex     = &locked;
    ai_input_ctx.input_buf = malloc(AI_INPUT_BUF_SIZE);
    tuya_ai_input_start_s(NULL, true);
    pump();
    // 480 ms of PCM accumulated while the uplink was stalled.
    record(1, 12);
    assert(uploaded == 0);
    blocked_until = 600;
    tuya_ai_input_stop_s(NULL);
    assert(elapsed == 600 && !timeouts && ends == 1 && uploaded == 12 * sizeof(frame));

    tuya_ai_input_start_s(NULL, false);
    pump();
    record(2, 10);
    AI_INPUT_SESSION_CTX_T *ctx   = ai_input_ctx.sctx[0];
    unsigned                epoch = ctx->pcm_epoch;
    blocked_until                 = elapsed + 690;
    tuya_ai_input_stop_s(NULL);
    assert(timeouts == 1 && ends == 1);
    tuya_ai_input_start_s(NULL, true);
    record(3, 1);
    assert(ends == 2 && uploaded == 22 * sizeof(frame));
    // A previous producer resumes its write after the second press.
    AI_RINGBUF_HEAD_T old = {.type = AI_PT_AUDIO, .len = sizeof(frame)};
    memset(frame, 2, sizeof(frame));
    assert(__ai_ringbuf_write(&old, frame, ctx, epoch) == OPRT_OK);
    record(3, 100);
    tuya_ai_input_stop_s(NULL);
    assert(ends == 3 && timeouts == 1 && uploaded == 123 * sizeof(frame));

    // A blocked sender must still accept the matching STOPs for two quick taps.
    blocked_until = elapsed + 1500;
    for (int i = 0; i < 3; ++i) {
        tuya_ai_input_start_s(NULL, true);
        tuya_ai_input_stop_s(NULL);
    }
    pump();
    assert(ends == 5 && starts == ends && timeouts == 3 && !ctx->accepting_pcm);
    assert(ctx->stops_requested == ctx->stops_completed && !ctx->ringbuf->used);
    // A full ring cannot block automatic VAD indefinitely. Disconnection
    // during capture must release the local session even without a cloud END.
    blocked_until = elapsed + 5000;
    tuya_ai_input_start_s(NULL, false);
    pump();
    while (tuya_ring_buff_free_size_get(ctx->ringbuf) >= sizeof(frame) + sizeof(old))
        record(6, 1);
    unsigned before = elapsed;
    assert(tuya_ai_audio_input_s(NULL, 0, 0, frame, sizeof(frame), sizeof(frame)) == OPRT_RESOURCE_NOT_READY);
    assert(elapsed - before == 600);
    connected     = false;
    blocked_until = 0;
    tuya_ai_input_stop_s(NULL);
    assert(!ctx->accepting_pcm && !ctx->ringbuf->used && timeouts == 3);
    assert(uploaded == 123 * sizeof(frame));
    __ai_input_free();
}
