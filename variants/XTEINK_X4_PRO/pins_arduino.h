/**
 * @file pins_arduino.h
 * @brief Arduino pin assignments for board_config.h.
 * @copyright Copyright (c) 2021-2026 Tuya Inc. All Rights Reserved.
 */
#pragma once
#include "../esp_common/pins.h"

#define LED_BUILTIN           0xFF
#define BUTTON_BUILTIN        0
#define TUYA_BUTTON_LEFT_PIN  BUTTON_BUILTIN
#define TUYA_BUTTON_RIGHT_PIN 7
#define TUYA_POWER_BUTTON_PIN 3

// The GT911 and CW2017 share the bus. Their power rails are application controlled.
#define SDA                       39
#define SCL                       38
#define TUYA_PERIPHERAL_POWER_PIN 1
#define TUYA_TOUCH_POWER_PIN      2 // active low
#define TUYA_TOUCH_INT_PIN        10
#define TUYA_TOUCH_RST_PIN        4
#define TUYA_TOUCH_I2C_ADDR       0x5D
#define TUYA_GAUGE_I2C_ADDR       0x63

// The 800x480 e-paper bus has no MISO. GPIO13 is software CS.
#define PIN_SPI0_MISO            0xFF
#define PIN_SPI0_MOSI            11
#define PIN_SPI0_SCK             12
#define PIN_SPI0_CS              13
#define TUYA_EPD_CS_PIN          PIN_SPI0_CS
#define TUYA_EPD_DC_PIN          18
#define TUYA_EPD_RST_PIN         14
#define TUYA_EPD_BUSY_PIN        6
#define TUYA_FRONTLIGHT_COOL_PIN 8
#define TUYA_FRONTLIGHT_WARM_PIN 9
#define TUYA_SD_POWER_PIN        5 // active low
#define TUYA_SD_CLK_PIN          41
#define TUYA_SD_CMD_PIN          42
#define TUYA_SD_D0_PIN           40

// No free ADC header. In particular GPIO1 and GPIO2 control the power rails.
static const uint8_t A0 = 0xFF, A1 = 0xFF, A2 = 0xFF;
static const uint8_t D0 = BUTTON_BUILTIN;
