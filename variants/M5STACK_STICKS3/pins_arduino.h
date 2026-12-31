/**
 * @file pins_arduino.h
 * @brief Arduino pin assignments for M5STACK_STICKS3.
 * @copyright Copyright (c) 2021-2026 Tuya Inc. All Rights Reserved.
 */
#pragma once
#include "../esp_common/pins.h"

#define LED_BUILTIN    0xFF
#define BUTTON_BUILTIN 11
#define BUTTON_2       12
#define SDA            47
#define SCL            48
#define PIN_SPI0_MISO  13
#define PIN_SPI0_MOSI  39
#define PIN_SPI0_SCK   40
#define PIN_SPI0_CS    41

static const uint8_t A0 = 1, A1 = 2, A2 = 3;
static const uint8_t D0 = 18;
