/**
 * @file pins_arduino.h
 * @brief Pin assignments for the S3 Bread Compact.
 * @copyright Copyright (c) 2026 Tuya Inc. All Rights Reserved.
 */

#pragma once
#include "../esp_common/pins.h"

// TuyaOpen boards/ESP32/ESP32S3_BREAD_COMPACT_WIFI and your_chat_bot.
#define BUTTON_BUILTIN     0
#define LED_BUILTIN        48
#define LED_BUILTIN_ACTIVE HIGH
#define RGB_BUILTIN        LED_BUILTIN
#define SDA                41
#define SCL                42
#define OLED_I2C_PORT      0
#define OLED_I2C_ADDR      0x3C
#define OLED_WIDTH         128
#define OLED_HEIGHT        32

// TuyaOpen tkl_i2s.c assigns I2S0 to the mic and I2S1 to the speaker.
#define MIC_I2S_BCLK 5
#define MIC_I2S_WS   4
#define MIC_I2S_DIN  6
#define SPK_I2S_BCLK 15
#define SPK_I2S_WS   16
#define SPK_I2S_DOUT 7

#define PIN_SPI0_MISO 13
#define PIN_SPI0_MOSI 11
#define PIN_SPI0_SCK  12
#define PIN_SPI0_CS   10

static const uint8_t A0 = 1, A1 = 2, A2 = 3;
static const uint8_t D0 = 18;

#ifdef __cplusplus
// TuyaOpen's indicator is dim red. Other colours are available to sketches.
extern "C" bool boardRgbWrite(uint8_t red, uint8_t green, uint8_t blue);
#define TUYA_WRITE_BUILTIN_LED(on) boardRgbWrite((on) ? 31 : 0, 0, 0)
#endif
