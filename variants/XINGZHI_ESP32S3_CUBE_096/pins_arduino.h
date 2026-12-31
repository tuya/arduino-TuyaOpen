/**
 * @file pins_arduino.h
 * @brief Arduino pin assignments for XINGZHI_ESP32S3_CUBE_096.
 * @copyright Copyright (c) 2021-2026 Tuya Inc. All Rights Reserved.
 */
#pragma once
#include "../esp_common/pins.h"

#define LED_BUILTIN    0xFF
#define BUTTON_BUILTIN 0
#define SDA            41
#define SCL            42
#define OLED_I2C_ADDR  0x3C
#define OLED_WIDTH     128
#define OLED_HEIGHT    64
#define PIN_SPI0_MISO  13
#define PIN_SPI0_MOSI  11
#define PIN_SPI0_SCK   12
#define PIN_SPI0_CS    10

static const uint8_t A0 = 1, A1 = 2, A2 = 3;
static const uint8_t D0 = 18;
