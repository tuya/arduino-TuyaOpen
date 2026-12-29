/**
 * @file TuyaBoardDisplay.h
 * @brief On-demand display support for TuyaOpen ESP32-S3 boards.
 * @copyright Copyright (c) 2026 Tuya Inc. All Rights Reserved.
 */
#pragma once
#include <Arduino.h>
#include <Wire.h>

#if defined(ARDUINO_WAVESHARE_ESP32S3_AMOLED_18)
extern "C" bool tuyaAmoledBegin(void);
extern "C" bool tuyaAmoledDrawRow(uint16_t y, const uint16_t *pixels);
#endif

namespace TuyaBoardDisplay
{
#if defined(ARDUINO_XINGZHI_ESP32S3_CUBE_096)
inline bool begin()
{
    Wire.begin();
    const uint8_t init[] = {0x00, 0xAE, 0xD5, 0x80, 0xA8, 63,   0xD3, 0,    0x40, 0x8D, 0x14,
                            0x20, 0,    0xA1, 0xC8, 0xDA, 0x12, 0x81, 0x60, 0xD9, 0xF1, 0xDB,
                            0x40, 0xA4, 0xA6, 0x21, 0,    127,  0x22, 0,    7,    0xAF};
    Wire.beginTransmission(OLED_I2C_ADDR);
    Wire.write(init, sizeof(init));
    return Wire.endTransmission() == 0;
}

// A page contains 128 columns of eight vertical pixels each.
inline bool drawPage(uint8_t page, const uint8_t *pixels)
{
    if (page >= 8 || !pixels)
        return false;
    const uint8_t window[] = {0, 0x21, 0, 127, 0x22, page, page};
    Wire.beginTransmission(OLED_I2C_ADDR);
    Wire.write(window, sizeof(window));
    if (Wire.endTransmission() != 0)
        return false;
    for (int x = 0; x < 128; x += 16) {
        Wire.beginTransmission(OLED_I2C_ADDR);
        Wire.write(0x40);
        Wire.write(pixels + x, 16);
        if (Wire.endTransmission() != 0)
            return false;
    }
    return true;
}
#elif defined(ARDUINO_WAVESHARE_ESP32S3_AMOLED_18)
inline bool readRegisters(uint8_t addr, uint8_t reg, uint8_t *data, size_t count)
{
    Wire.beginTransmission(addr);
    Wire.write(reg);
    if (Wire.endTransmission() != 0 || Wire.requestFrom(addr, count) != count)
        return false;
    for (size_t i = 0; i < count; i++)
        data[i] = Wire.read();
    return true;
}

inline bool expanderWrite(uint8_t reg, uint8_t value)
{
    Wire.beginTransmission(EXPANDER_I2C_ADDR);
    Wire.write(reg);
    Wire.write(value);
    return Wire.endTransmission() == 0;
}

inline bool begin()
{
    static bool ready = false;
    if (ready)
        return true;
    Wire.begin();
    // Follow TuyaOpen's TCA9554 reset sequence without changing unrelated outputs.
    uint8_t config, output;
    if (!readRegisters(EXPANDER_I2C_ADDR, 3, &config, 1) || !readRegisters(EXPANDER_I2C_ADDR, 1, &output, 1))
        return false;
    output = (output & ~0x10) | 0x07;
    if (!expanderWrite(1, output) || !expanderWrite(3, config & ~0x17))
        return false;
    delay(100);
    if (!expanderWrite(1, output & ~0x07))
        return false;
    delay(300);
    if (!expanderWrite(1, output))
        return false;
    delay(120);
    ready = tuyaAmoledBegin();
    return ready;
}

inline bool readTouch(uint16_t &x, uint16_t &y)
{
    uint8_t point[5];
    if (!readRegisters(TOUCH_I2C_ADDR, 2, point, sizeof(point)) || !(point[0] & 15))
        return false;
    x = ((point[1] & 15) << 8) | point[2];
    y = ((point[3] & 15) << 8) | point[4];
    return true;
}

// The caller supplies LCD_WIDTH pixels in native RGB565 order.
inline bool drawRow(uint16_t y, const uint16_t *pixels)
{
    return tuyaAmoledDrawRow(y, pixels);
}
#endif
} // namespace TuyaBoardDisplay
