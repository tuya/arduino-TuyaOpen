/**
 * @file TuyaResources.cpp
 * @brief T5 WeChat UI and alert bindings for vendor-T5 resources.
 * @copyright Copyright (c) 2026 Tuya Inc. All Rights Reserved.
 */
#ifdef TUYA_T5_RESOURCES
#include "TuyaResources.h"
#include "tuya_resource_selection.h"
#include "TuyaAI.h"
#include "ai_ui_icon_font.h"
#include "lv_vendor.h"
#include "ai_audio_player.h"
#include <atomic>
#include <cstdio>
#include <cstring>

extern "C" {
#define DECLARE_FONT(name) LV_FONT_DECLARE(font_##name);
TUYA_TEXT_FONTS(DECLARE_FONT)
#undef DECLARE_FONT
}

namespace
{
struct Font {
    const char      *name;
    const lv_font_t *data;
};
#define FONT_ENTRY(name) {#name, &font_##name},
const Font fonts[] = {TUYA_TEXT_FONTS(FONT_ENTRY)};
#undef FONT_ENTRY

struct Entry {
    const char *key;
    const char *value;
};
struct Speech {
    const uint8_t *data;
    uint32_t       size;
};
struct Locale {
    const char   *code;
    const Entry  *dictionary;
    const Speech *alerts;
};

#define CLIP(name)                                                                                                     \
    {                                                                                                                  \
        name, sizeof(name)                                                                                             \
    }
// The order follows AI_AUDIO_ALERT_TYPE_E in vendor-T5 0.0.9.
#define ALERTS(suffix)                                                                                                 \
    {                                                                                                                  \
        CLIP(media_src_prologue_##suffix), CLIP(media_src_network_conn_##suffix),                                      \
            CLIP(media_src_network_config_##suffix), CLIP(media_src_network_conn_success_##suffix),                    \
            CLIP(media_src_network_conn_failed_##suffix), CLIP(media_src_network_reconfigure_##suffix),                \
            CLIP(media_src_low_battery_##suffix), CLIP(media_src_please_again_##suffix),                               \
            CLIP(media_src_long_press_##suffix), CLIP(media_src_press_talk_##suffix),                                  \
            CLIP(media_src_wakeup_chat_##suffix), CLIP(media_src_free_chat_##suffix), CLIP(media_src_ai_##suffix)      \
    }
static_assert(AI_AUDIO_ALERT_MAX == 13, "Unexpected T5 alert ABI");

#ifdef TUYA_LANGUAGES_ZH
const Entry zh[] = {
#include "text_zh.inc"
    {nullptr, nullptr}};
#ifdef TUYA_AUDIO_ZH
#include "alerts_zh.inc"
const Speech zhAudio[] = ALERTS(zh);
#else
constexpr const Speech *zhAudio = nullptr;
#endif
#endif
#ifdef TUYA_LANGUAGES_EN
const Entry en[] = {
#include "text_en.inc"
    {nullptr, nullptr}};
#ifdef TUYA_AUDIO_EN
#include "alerts_en.inc"
const Speech enAudio[] = ALERTS(en);
#else
constexpr const Speech *enAudio = nullptr;
#endif
#endif
const Locale locales[] = {
#ifdef TUYA_LANGUAGES_ZH
    {"zh-CN", zh, zhAudio},
#endif
#ifdef TUYA_LANGUAGES_EN
    {"en-US", en, enAudio},
#endif
};

const Locale *findLocale(const char *code)
{
    for (const auto &item : locales) {
        if (code && !strcmp(code, item.code))
            return &item;
    }
    return nullptr;
}

std::atomic<const Locale *> current{&locales[TUYA_DEFAULT_LOCALE_INDEX]};
std::atomic<const Font *>   selected{&fonts[TUYA_DEFAULT_FONT_INDEX]};
std::atomic<const char *>   statusKey{"INITIALIZING"};
std::atomic<const char *>   modeKey{nullptr};
std::atomic<bool>           attached{false};
const char                  kvKey[]       = "arduino.ai.ui";
const lv_font_t            *displayedFont = nullptr;

void send(AI_UI_DISP_TYPE_E type, const char *key)
{
    if (!key || !attached.load())
        return;
    const char *value = TuyaResources.text(key);
    ai_ui_disp_msg(type, (uint8_t *)value, strlen(value));
}

void refreshText()
{
    send(AI_UI_DISP_STATUS, statusKey.load());
    send(AI_UI_DISP_CHAT_MODE, modeKey.load());
}

// Run on the LVGL thread. Preserve icons, emoji, message contents and other fonts.
void updateFont(lv_obj_t *obj, const lv_font_t *oldFont, const lv_font_t *newFont)
{
    if (lv_obj_get_style_text_font(obj, LV_PART_MAIN) == oldFont) {
        lv_obj_set_style_text_font(obj, newFont, LV_PART_MAIN);
    }
    for (uint32_t i = 0; i < lv_obj_get_child_count(obj); ++i) {
        updateFont(lv_obj_get_child(obj, i), oldFont, newFont);
    }
}

void refreshFont(lv_timer_t *)
{
    const auto *font = selected.load()->data;
    if (displayedFont == font)
        return;
    auto *screen = lv_screen_active();
    if (!screen)
        return;
    updateFont(screen, displayedFont, font);
    lv_obj_update_layout(screen);
    displayedFont = font;
}
} // namespace

TuyaResourcesClass TuyaResources;

extern "C" lv_font_t *__wrap_ai_ui_get_text_font(void)
{
    return const_cast<lv_font_t *>(selected.load()->data);
}

extern "C" OPERATE_RET __wrap_ai_audio_player_alert(AI_AUDIO_ALERT_TYPE_E type)
{
    if (static_cast<unsigned>(type) >= AI_AUDIO_ALERT_MAX)
        return OPRT_INVALID_PARM;
    const auto *alerts = current.load()->alerts;
    if (!alerts)
        return OPRT_NOT_SUPPORTED;
    const auto &clip = alerts[type];
    return ai_audio_play_data(AI_AUDIO_CODEC_MP3, const_cast<uint8_t *>(clip.data), clip.size);
}

bool tuya_ui::attach()
{
    if (attached.load())
        return true;
    lv_vendor_disp_lock();
    displayedFont = selected.load()->data;
    auto *timer   = lv_timer_create(refreshFont, 100, nullptr);
    lv_vendor_disp_unlock();
    if (!timer)
        return false;
    attached.store(true);
    refreshText();
    return true;
}

void tuya_ui::status(const char *key)
{
    statusKey.store(key);
    send(AI_UI_DISP_STATUS, key);
}

void tuya_ui::mode(int value)
{
    const char *key;
    switch (value) {
    case AI_CHAT_MODE_HOLD:
        key = "HOLD_TALK";
        break;
    case AI_CHAT_MODE_ONE_SHOT:
        key = "TRIG_TALK";
        break;
    case AI_CHAT_MODE_WAKEUP:
        key = "WAKEUP_TALK";
        break;
    case AI_CHAT_MODE_FREE:
        key = "FREE_TALK";
        break;
    default:
        return;
    }
    modeKey.store(key);
    send(AI_UI_DISP_CHAT_MODE, key);
}

bool TuyaResourcesClass::setLanguage(const char *code)
{
    auto *locale = findLocale(code);
    if (!locale)
        return false;
    current.store(locale);
    refreshText();
    return true;
}

bool TuyaResourcesClass::setTextFont(const char *name)
{
    for (const auto &font : fonts) {
        if (name && !strcmp(name, font.name)) {
            selected.store(&font);
            return true;
        }
    }
    return false;
}

const char *TuyaResourcesClass::getLanguage() const
{
    return current.load()->code;
}
const char *TuyaResourcesClass::getTextFontName() const
{
    return selected.load()->name;
}

const char *TuyaResourcesClass::text(const char *key) const
{
    if (!key)
        return "";
    for (auto *entry = current.load()->dictionary; entry->key; ++entry) {
        if (!strcmp(key, entry->key))
            return entry->value;
    }
    return key;
}

bool TuyaResourcesClass::save()
{
    char preference[48];
    int  len = snprintf(preference, sizeof(preference), "%s,%s", getLanguage(), getTextFontName());
    return len > 0 && size_t(len) < sizeof(preference) &&
           tal_kv_set(kvKey, (const uint8_t *)preference, len) == OPRT_OK;
}

bool TuyaResourcesClass::begin()
{
    uint8_t *data = nullptr;
    size_t   len  = 0;
    if (tal_kv_get(kvKey, &data, &len) != OPRT_OK || !data)
        return false;
    char preference[48] = {};
    if (len < sizeof(preference))
        memcpy(preference, data, len);
    tal_kv_free(data);
    auto *comma = strchr(preference, ',');
    if (!comma)
        return false;
    *comma = 0;
    if (!findLocale(preference) || !setTextFont(comma + 1))
        return false;
    return setLanguage(preference);
}
#endif
