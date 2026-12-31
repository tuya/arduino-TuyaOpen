/**
 * @file pins_arduino.h
 * @brief Arduino pin assignments for NICEMCU_T5_2_8ISP.
 * @copyright Copyright (c) 2021-2026 Tuya Inc. All Rights Reserved.
 */
#pragma once

#define TUYA_DEFAULT_WIRE_PORT 1
#define BUTTON_BUILTIN         8
#define LED_BUILTIN            0xFF
#define TUYA_SPEAKER_EN_PIN    7
#define TUYA_LCD_BL_PIN        9
#define TUYA_LCD_SCK_PIN       44
#define TUYA_LCD_CS_PIN        45
#define TUYA_LCD_DC_PIN        47
#define TUYA_LCD_RST_PIN       6
#define TUYA_TOUCH_RST_PIN     23
#define TUYA_SD_CLK_PIN        14
#define TUYA_SD_CMD_PIN        15
#define TUYA_SD_D0_PIN         16

#include "../t5_common/pins.h"
