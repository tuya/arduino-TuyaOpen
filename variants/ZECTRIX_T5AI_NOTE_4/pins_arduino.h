/**
 * @file pins_arduino.h
 * @brief Arduino pin assignments for ZECTRIX_T5AI_NOTE_4.
 * @copyright Copyright (c) 2021-2026 Tuya Inc. All Rights Reserved.
 */
#pragma once

// V1.1 uses GPIO34 for LED_G. GPIO21 is the charger input, not SDA.
#define BUTTON_BUILTIN       43
#define LED_BUILTIN          34
#define LED_BUILTIN_ACTIVE   LOW
#define TUYA_WIRE_SDA        0xFF
#define TUYA_WIRE_SCL        0xFF
#define TUYA_BUTTON_PGUP_PIN 12
#define TUYA_BUTTON_PGDN_PIN 24
#define TUYA_POWER_HOLD_PIN  44
#define TUYA_SPEAKER_EN_PIN  45
#define TUYA_EPD_MOSI_PIN    4
#define TUYA_EPD_SCK_PIN     2
#define TUYA_EPD_CS_PIN      3
#define TUYA_EPD_DC_PIN      9
#define TUYA_EPD_RST_PIN     28
#define TUYA_EPD_BUSY_PIN    26
#define TUYA_EPD_POWER_PIN   23
#define TUYA_SD_POWER_PIN    8
#define TUYA_SD_CLK_PIN      14
#define TUYA_SD_CMD_PIN      15
#define TUYA_SD_D0_PIN       16
#define TUYA_CHARGE_PIN      21

#include "../t5_common/pins.h"
