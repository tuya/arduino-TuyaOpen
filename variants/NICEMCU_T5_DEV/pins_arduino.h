/**
 * @file pins_arduino.h
 * @brief Arduino pin assignments for NICEMCU_T5_DEV.
 * @copyright Copyright (c) 2021-2026 Tuya Inc. All Rights Reserved.
 */
#pragma once

// Optional external I2S wiring from the board README.
#define BUTTON_BUILTIN    0
#define LED_BUILTIN       0xFF
#define TUYA_I2S_BCLK_PIN 40
#define TUYA_I2S_WS_PIN   41
#define TUYA_I2S_DIN_PIN  42
#define TUYA_I2S_DOUT_PIN 43

#include "../t5_common/pins.h"
