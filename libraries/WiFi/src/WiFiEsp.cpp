/**
 * @file WiFiEsp.cpp
 * @brief Keep ESP-IDF event types separate from Arduino WiFiGeneric.h.
 * @copyright Copyright (c) 2021-2026 Tuya Inc. All Rights Reserved.
 */
#ifdef ARDUINO_CHIP_esp32
#include "esp_wifi.h"

bool espDisconnectStation()
{
    return esp_wifi_disconnect() == ESP_OK;
}

bool espSetStationSleep(bool enabled)
{
    // The ESP TKL "disable" path still selects minimum modem sleep.
    return esp_wifi_set_ps(enabled ? WIFI_PS_MIN_MODEM : WIFI_PS_NONE) == ESP_OK;
}
#endif
