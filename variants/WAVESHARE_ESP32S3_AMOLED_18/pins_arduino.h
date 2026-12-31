/**
 * @file pins_arduino.h
 * @brief Arduino pin assignments for WAVESHARE_ESP32S3_AMOLED_18.
 * @copyright Copyright (c) 2021-2026 Tuya Inc. All Rights Reserved.
 */
#pragma once
#include "../esp_common/pins.h"

#define LED_BUILTIN    0xFF
#define BUTTON_BUILTIN 0
// The panel owns SPI2_HOST. Route the SD bus through SPI3_HOST.
#define TUYA_DEFAULT_SPI_PORT TUYA_SPI_NUM_1
#define SDA                   15
#define SCL                   14
#define PIN_SPI1_MISO         3
#define PIN_SPI1_MOSI         1
#define PIN_SPI1_SCK          2
// SD CS is TCA9554 EXIO7, not an ESP GPIO. Disable hardware CS in TKL.
#define PIN_SPI1_CS        0
#define SD_CS_EXPANDER_PIN 7
#define TOUCH_INT_PIN      21
#define LCD_CS_PIN         12
#define LCD_SCK_PIN        11
#define LCD_D0_PIN         4
#define LCD_D1_PIN         5
#define LCD_D2_PIN         6
#define LCD_D3_PIN         7
#define LCD_WIDTH          368
#define LCD_HEIGHT         448
#define TOUCH_I2C_ADDR     0x38
#define EXPANDER_I2C_ADDR  0x20

static const uint8_t A0 = 1, A1 = 2, A2 = 3;
static const uint8_t D0 = 18;
