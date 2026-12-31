/**
 * @file pins_arduino.h
 * @brief Arduino pin assignments for SEEED_ESP32S3_XIAO_SENSE.
 * @copyright Copyright (c) 2021-2026 Tuya Inc. All Rights Reserved.
 */
#pragma once
#include "../esp_common/pins.h"

#define BUTTON_BUILTIN 0
#define LED_BUILTIN    21
#define SDA            5
#define SCL            6
#define PIN_SPI0_MISO  8
#define PIN_SPI0_MOSI  9
#define PIN_SPI0_SCK   7
#define PIN_SPI0_CS    21

static const uint8_t A0 = 1, A1 = 2, A2 = 3;
static const uint8_t D0 = 18;
