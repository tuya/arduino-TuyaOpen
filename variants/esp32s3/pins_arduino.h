/**
 * @file pins_arduino.h
 * @brief Arduino pin assignments for esp32s3.
 * @copyright Copyright (c) 2021-2026 Tuya Inc. All Rights Reserved.
 */
#pragma once
#include "../esp_common/pins.h"

// Board wiring from TuyaOpen boards/ESP32. Prefer the SD bus when present.
#if defined(ARDUINO_WAVESHARE_ESP32S3_AMOLED_18)
// The panel owns SPI2_HOST. Route the SD bus through SPI3_HOST.
#define TUYA_DEFAULT_SPI_PORT TUYA_SPI_NUM_1
#define SDA           15
#define SCL           14
#define PIN_SPI1_MISO 3
#define PIN_SPI1_MOSI 1
#define PIN_SPI1_SCK  2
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
#elif defined(ARDUINO_SEEED_ESP32S3_XIAO_SENSE)
#define LED_BUILTIN   21
#define SDA           5
#define SCL           6
#define PIN_SPI0_MISO 8
#define PIN_SPI0_MOSI 9
#define PIN_SPI0_SCK  7
#define PIN_SPI0_CS   21
#elif defined(ARDUINO_M5STACK_STICKS3)
#define BUTTON_BUILTIN 11
#define BUTTON_2       12
#define SDA            47
#define SCL            48
#define PIN_SPI0_MISO  13
#define PIN_SPI0_MOSI  39
#define PIN_SPI0_SCK   40
#define PIN_SPI0_CS    41
#elif defined(ARDUINO_DNESP32S3_BOX)
#define LED_BUILTIN   4
#define SDA           48
#define SCL           45
#define PIN_SPI0_MISO 15
#define PIN_SPI0_MOSI 16
#define PIN_SPI0_SCK  7
#define PIN_SPI0_CS   17
#elif defined(ARDUINO_DNESP32S3_BOX2_WIFI)
#define SDA           48
#define SCL           47
#define PIN_SPI0_MISO 18
#define PIN_SPI0_MOSI 16
#define PIN_SPI0_SCK  17
#define PIN_SPI0_CS   15
#else
#if defined(ARDUINO_XINGZHI_ESP32S3_CUBE_096)
#define SDA           41
#define SCL           42
#define OLED_I2C_ADDR 0x3C
#elif defined(ARDUINO_DNESP32S3) || defined(ARDUINO_ESP32S3_BREAD_COMPACT_WIFI)
#define SDA 41
#define SCL 42
#else
#define SDA 8
#define SCL 9
#endif
#define PIN_SPI0_MISO 13
#define PIN_SPI0_MOSI 11
#define PIN_SPI0_SCK  12
#ifdef ARDUINO_DNESP32S3
#define PIN_SPI0_CS 2
#else
#define PIN_SPI0_CS 10
#endif
#endif

#ifndef BUTTON_BUILTIN
#define BUTTON_BUILTIN 0
#endif
#ifndef LED_BUILTIN
#if defined(ARDUINO_ESP32S3) || defined(ARDUINO_ESP32S3_BREAD_COMPACT_WIFI)
#define LED_BUILTIN 48
#else
// No directly driven indicator. The TKL GPIO driver rejects out-of-range pins.
#define LED_BUILTIN 0xFF
#endif
#endif

static const uint8_t A0 = 1, A1 = 2, A2 = 3;
static const uint8_t D0 = 18;
