/**
 * @file t5_resources.cpp
 * @brief Host fakes for testing the T5 resource bindings without a display or persistent storage.
 * @copyright Copyright (c) 2026 Tuya Inc. All Rights Reserved.
 */
#include <cassert>
#include <cstdint>
#include <string>

using OPERATE_RET           = int;
using AI_AUDIO_ALERT_TYPE_E = int;
enum { OPRT_OK, OPRT_NOT_SUPPORTED, OPRT_INVALID_PARM, AI_AUDIO_CODEC_MP3, AI_AUDIO_ALERT_MAX = 13 };
enum AI_UI_DISP_TYPE_E { AI_UI_DISP_STATUS, AI_UI_DISP_CHAT_MODE };
enum { AI_CHAT_MODE_HOLD, AI_CHAT_MODE_ONE_SHOT, AI_CHAT_MODE_WAKEUP, AI_CHAT_MODE_FREE };
static std::string messages[2], preference;
static uint8_t     played;
void               ai_ui_disp_msg(AI_UI_DISP_TYPE_E type, uint8_t *s, size_t size)
{
    messages[type].assign(reinterpret_cast<char *>(s), size);
}
int ai_audio_play_data(int codec, uint8_t *data, uint32_t size)
{
    assert(codec == AI_AUDIO_CODEC_MP3 && size);
    played = data[0];
    return OPRT_OK;
}
int tal_kv_get(const char *, uint8_t **data, size_t *size)
{
    *size = preference.size();
    *data = reinterpret_cast<uint8_t *>(preference.data());
    return *size ? OPRT_OK : -1;
}
int tal_kv_set(const char *, const uint8_t *data, size_t len)
{
    preference.assign(reinterpret_cast<const char *>(data), len);
    return OPRT_OK;
}
void tal_kv_free(void *) {}

using lv_font_t = int;
#define LV_FONT_DECLARE(name) const lv_font_t name = __LINE__
struct lv_obj_t {
    const lv_font_t *font;
    lv_obj_t        *child;
};
constexpr int   LV_PART_MAIN = 0;
static lv_obj_t screen;
struct lv_timer_t {
};
static void (*tick)(lv_timer_t *);
lv_timer_t *lv_timer_create(void (*cb)(lv_timer_t *), int, void *)
{
    static lv_timer_t timer;
    assert(!tick);
    tick = cb;
    return &timer;
}
void      lv_vendor_disp_lock() {}
void      lv_vendor_disp_unlock() {}
lv_obj_t *lv_screen_active()
{
    return &screen;
}
void             lv_obj_update_layout(lv_obj_t *) {}
const lv_font_t *lv_obj_get_style_text_font(lv_obj_t *obj, int)
{
    return obj->font;
}
void lv_obj_set_style_text_font(lv_obj_t *obj, const lv_font_t *font, int)
{
    obj->font = font;
}
unsigned lv_obj_get_child_count(lv_obj_t *obj)
{
    return obj->child != nullptr;
}
lv_obj_t *lv_obj_get_child(lv_obj_t *obj, unsigned)
{
    return obj->child;
}

#include "TuyaResources.cpp"

int main()
{
    assert(!TuyaResources.begin());
    assert(!strcmp(TuyaResources.getLanguage(), "en-US"));
    assert(!strcmp(TuyaResources.text("MISSING"), "MISSING"));
    assert(!TuyaResources.setLanguage("fr"));
    assert(!TuyaResources.setTextFont(nullptr));
    assert(__wrap_ai_ui_get_text_font() == &font_puhui_18_2);
    lv_font_t icon = 0;
    lv_obj_t  label{__wrap_ai_ui_get_text_font(), nullptr};
    screen = {&icon, &label};
    tuya_ui::mode(AI_CHAT_MODE_HOLD);
    tuya_ui::status("STANDBY");
    assert(tuya_ui::attach() && tuya_ui::attach());
    assert(messages[0] == "Ready" && messages[1] == "Hold");
    assert(__wrap_ai_audio_player_alert(0) == OPRT_OK && played == 1);
    assert(__wrap_ai_audio_player_alert(AI_AUDIO_ALERT_MAX) == OPRT_INVALID_PARM);
    assert(TuyaResources.setLanguage("zh-CN"));
    assert(messages[0] == "ReadyZH" && messages[1] == "HoldZH");
    assert(__wrap_ai_audio_player_alert(0) == OPRT_NOT_SUPPORTED);
    assert(TuyaResources.setTextFont("puhui_14_1"));
    tick(nullptr);
    assert(label.font == &font_puhui_14_1 && screen.font == &icon);
    assert(TuyaResources.save());
    assert(TuyaResources.setLanguage("en-US") && TuyaResources.setTextFont("puhui_18_2"));
    assert(TuyaResources.begin());
    assert(!strcmp(TuyaResources.getLanguage(), "zh-CN"));
    assert(!strcmp(TuyaResources.getTextFontName(), "puhui_14_1"));
    preference = "en-US,removed";
    assert(!TuyaResources.begin() && !strcmp(TuyaResources.getLanguage(), "zh-CN"));
    preference.assign(100, 'x');
    assert(!TuyaResources.begin());
}
