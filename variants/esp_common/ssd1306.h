/**
 * @file ssd1306.h
 * @brief Control SSD1306 OLED panels over Arduino Wire.
 * @copyright Copyright (c) 2026 Tuya Inc. All Rights Reserved.
 */

#pragma once
#include <Arduino.h>
#include <Wire.h>

namespace TuyaBoardDisplay
{
static_assert(OLED_WIDTH == 128 && (OLED_HEIGHT == 32 || OLED_HEIGHT == 64), "Unsupported SSD1306 geometry");
inline bool begin()
{
    Wire.begin();
    // Set the multiplex ratio, COM wiring and page range for this glass.
    constexpr uint8_t lastPage = OLED_HEIGHT / 8 - 1;
    constexpr uint8_t comPins  = OLED_HEIGHT == 32 ? 0x02 : 0x12;
    const uint8_t     init[]   = {
              0x00, 0xAE, 0xD5, 0x80, 0xA8, OLED_HEIGHT - 1, 0xD3, 0,    0x40,     0x8D, 0x14,
              0x20, 0,    0xA1, 0xC8, 0xDA, comPins,         0x81, 0x60, 0xD9,     0xF1, 0xDB,
              0x40, 0xA4, 0xA6, 0x21, 0,    OLED_WIDTH - 1,  0x22, 0,    lastPage, 0xAF,
    };
    Wire.beginTransmission(OLED_I2C_ADDR);
    Wire.write(init, sizeof(init));
    return Wire.endTransmission() == 0;
}

// A page contains 128 columns of eight vertical pixels each.
inline bool drawPage(uint8_t page, const uint8_t *pixels)
{
    if (page >= OLED_HEIGHT / 8 || !pixels)
        return false;
    const uint8_t window[] = {0, 0x21, 0, OLED_WIDTH - 1, 0x22, page, page};
    Wire.beginTransmission(OLED_I2C_ADDR);
    Wire.write(window, sizeof(window));
    if (Wire.endTransmission() != 0)
        return false;
    for (int x = 0; x < OLED_WIDTH; x += 16) {
        Wire.beginTransmission(OLED_I2C_ADDR);
        Wire.write(0x40);
        Wire.write(pixels + x, 16);
        if (Wire.endTransmission() != 0)
            return false;
    }
    return true;
}
} // namespace TuyaBoardDisplay
