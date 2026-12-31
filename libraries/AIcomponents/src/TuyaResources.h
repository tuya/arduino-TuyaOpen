/**
 * @file TuyaResources.h
 * @brief Application-selected T5 AI text, fonts and spoken alerts.
 * @copyright Copyright (c) 2026 Tuya Inc. All Rights Reserved.
 */
#pragma once

#ifdef TUYA_T5_RESOURCES
class TuyaResourcesClass
{
public:
    // Load optional saved preferences after KV initialization, before UI.begin().
    bool        begin();
    bool        save();
    bool        setLanguage(const char *locale);
    bool        setTextFont(const char *name);
    const char *getLanguage() const;
    const char *getTextFontName() const;
    const char *text(const char *key) const;
};

extern TuyaResourcesClass TuyaResources;

namespace tuya_ui
{
bool attach();
void status(const char *key);
void mode(int value);
} // namespace tuya_ui
#endif
