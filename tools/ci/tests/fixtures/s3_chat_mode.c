/**
 * @file s3_chat_mode.c
 * @brief Test chatbot mode changes and timeout handling.
 * @copyright Copyright (c) 2026 Tuya Inc. All Rights Reserved.
 */

// Exercise the actual mode init/task/deinit with a wrapping millisecond clock.
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stddef.h>

typedef int OPERATE_RET;
typedef int TKL_KWS_WAKEUP_WORD_E;
typedef enum {
    AI_MODE_STATE_INVALID,
    AI_MODE_STATE_INIT,
    AI_MODE_STATE_IDLE,
    AI_MODE_STATE_LISTEN,
    AI_MODE_STATE_UPLOAD,
    AI_MODE_STATE_THINK,
    AI_MODE_STATE_SPEAK
} AI_MODE_STATE_E;
static uint32_t now;
static bool     playing;
#define OPRT_OK                      0
#define tal_system_get_millisecond() now
#define ai_audio_player_is_playing() playing
#define PR_DEBUG(...)
#define PR_NOTICE(...)
#define ai_audio_input_wakeup_mode_set(...)
#define ai_audio_input_wakeup_set(...)
#define ai_audio_input_reset(...)
#define ai_audio_player_stop(...)
#define ai_audio_player_alert(...)
#define tuya_ai_input_stop(...)
#define tuya_ai_agent_server_vad_ctrl(...)
#define tuya_ai_agent_event(...)
#define ai_user_event_notify(...)
#define tkl_vad_set_threshold(...)
#define tkl_kws_reg_wakeup_cb(...)
#define tkl_kws_enable(...)
#define tkl_kws_disable(...)

#include "mode.c"

int main(void)
{
    now = UINT32_MAX - 500;
    for (int i = 0; i < 10000; ++i) {
        assert(mode_init() == OPRT_OK);
        mode_task(NULL);
        assert(!sg_idle_armed && sg_mode_cur_state == AI_MODE_STATE_IDLE);
        sg_mode_set_state = AI_MODE_STATE_LISTEN;
        mode_task(NULL);
        now += 29999;
        mode_task(NULL);
        assert(sg_mode_set_state == AI_MODE_STATE_LISTEN);
        playing = true;
        now++;
        mode_task(NULL);
        assert(sg_mode_set_state == AI_MODE_STATE_LISTEN);
        playing = false;
        now += 30000;
        mode_task(NULL);
        mode_task(NULL);
        assert(!sg_idle_armed && sg_mode_cur_state == AI_MODE_STATE_IDLE);
        sg_mode_set_state = AI_MODE_STATE_THINK;
        mode_task(NULL);
        assert(sg_idle_armed);
        assert(mode_deinit() == OPRT_OK);
        assert(!sg_idle_armed && sg_mode_cur_state == AI_MODE_STATE_INVALID);
    }
}
