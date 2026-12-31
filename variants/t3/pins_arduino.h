/**
 * @file pins_arduino.h
 * @brief Arduino pin assignments for t3.
 * @copyright Copyright (c) 2021-2026 Tuya Inc. All Rights Reserved.
 */
#pragma once

#define LED_BUILTIN    36
#define BUTTON_BUILTIN 32

// i2c
#define SCL (40)
#define SDA (41)

#define PIN_SPI0_MISO (17)
#define PIN_SPI0_MOSI (16)
#define PIN_SPI0_SCK  (14)
#define PIN_SPI0_CS   (15)

#include "../t3_common/pins.h"
