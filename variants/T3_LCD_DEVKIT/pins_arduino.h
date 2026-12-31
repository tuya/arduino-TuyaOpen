/**
 * @file pins_arduino.h
 * @brief Arduino pin assignments for T3_LCD_DEVKIT.
 * @copyright Copyright (c) 2021-2026 Tuya Inc. All Rights Reserved.
 */
#pragma once

// GPIO32 is the backlight. GPIO17 resets the LCD. Neither is generic I/O.
#define LED_BUILTIN      0xFF
#define BUTTON_BUILTIN   0xFF
#define SDA              13
#define SCL              12
#define PIN_SPI0_MISO    0xFF
#define PIN_SPI0_MOSI    16
#define PIN_SPI0_SCK     14
#define PIN_SPI0_CS      40
#define TUYA_LCD_CS_PIN  PIN_SPI0_CS
#define TUYA_LCD_BL_PIN  32
#define TUYA_LCD_DC_PIN  15
#define TUYA_LCD_RST_PIN 17
#define TUYA_LCD_WIDTH   240
#define TUYA_LCD_HEIGHT  240

#include "../t3_common/pins.h"
