/**
 * @file pins_arduino.h
 * @brief Arduino pin assignments for LCKFB_T5AI_TOUCH.
 * @copyright Copyright (c) 2021-2026 Tuya Inc. All Rights Reserved.
 */
#pragma once

#define TUYA_DEFAULT_WIRE_PORT 1
#define BUTTON_BUILTIN         7
#define LED_BUILTIN            0xFF
#define TUYA_WIRE_SDA          43
#define TUYA_WIRE_SCL          42
#define TUYA_SPEAKER_EN_PIN    23
#define TUYA_LCD_SCK_PIN       2
#define TUYA_LCD_MOSI_PIN      4
#define TUYA_LCD_CS_PIN        3
#define TUYA_LCD_DC_PIN        5
#define TUYA_LCD_RST_PIN       12
#define TUYA_LCD_POWER_PIN     13
#define TUYA_TOUCH_INT_PIN     45
#define TUYA_TOUCH_RST_PIN     46
#define TUYA_IMU_INT_PIN       44
#define TUYA_SENSOR_POWER_PIN  24

#include "../t5_common/pins.h"
