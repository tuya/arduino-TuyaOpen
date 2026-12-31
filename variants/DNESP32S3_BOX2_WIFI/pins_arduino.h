/**
 * @file pins_arduino.h
 * @brief Arduino pin assignments for DNESP32S3_BOX2_WIFI.
 * @copyright Copyright (c) 2021-2026 Tuya Inc. All Rights Reserved.
 */
#pragma once
#include "../esp_common/pins.h"

#define LED_BUILTIN    0xFF
#define BUTTON_BUILTIN 0
#define SDA            48
#define SCL            47
#define PIN_SPI0_MISO  18
#define PIN_SPI0_MOSI  16
#define PIN_SPI0_SCK   17
#define PIN_SPI0_CS    15

static const uint8_t A0 = 1, A1 = 2, A2 = 3;
static const uint8_t D0 = 18;
