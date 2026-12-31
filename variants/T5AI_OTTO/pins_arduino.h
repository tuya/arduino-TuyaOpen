/**
 * @file pins_arduino.h
 * @brief Arduino pin assignments for T5AI_OTTO.
 * @copyright Copyright (c) 2021-2026 Tuya Inc. All Rights Reserved.
 */
#pragma once

// Expansion connector only. Backlight polarity depends on the installed panel.
#define BUTTON_BUILTIN      0xFF
#define LED_BUILTIN         0xFF
#define TUYA_SPEAKER_EN_PIN 27
#define TUYA_LCD_BL_PIN     5
#define TUYA_LCD_CS_PIN     13
#define TUYA_LCD_DC_PIN     17
#define TUYA_LCD_RST_PIN    19

#include "../t5_common/pins.h"
