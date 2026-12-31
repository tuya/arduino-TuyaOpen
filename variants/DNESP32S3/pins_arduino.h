/**
 * @file pins_arduino.h
 * @brief Arduino pin assignments for DNESP32S3.
 * @copyright Copyright (c) 2021-2026 Tuya Inc. All Rights Reserved.
 */
#pragma once
#include "../esp_common/pins.h"

#define LED_BUILTIN    0xFF
#define BUTTON_BUILTIN 0
#define SDA            41
#define SCL            42
#define PIN_SPI0_MISO  13
#define PIN_SPI0_MOSI  11
#define PIN_SPI0_SCK   12
#define PIN_SPI0_CS    2

static const uint8_t A0 = 1, A1 = 2, A2 = 3;
static const uint8_t D0 = 18;
