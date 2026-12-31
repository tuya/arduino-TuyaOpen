/**
 * @file pins_arduino.h
 * @brief Arduino pin assignments for DNESP32S3_BOX.
 * @copyright Copyright (c) 2021-2026 Tuya Inc. All Rights Reserved.
 */
#pragma once
#include "../esp_common/pins.h"

#define BUTTON_BUILTIN 0
#define LED_BUILTIN    4
#define SDA            48
#define SCL            45
#define PIN_SPI0_MISO  15
#define PIN_SPI0_MOSI  16
#define PIN_SPI0_SCK   7
#define PIN_SPI0_CS    17

static const uint8_t A0 = 1, A1 = 2, A2 = 3;
static const uint8_t D0 = 18;
