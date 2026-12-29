/**
 * @file esp32c6_hw_port.c
 * @brief Analog channel mapping for esp32c6.
 * @copyright Copyright (c) 2021-2026 Tuya Inc. All Rights Reserved.
 */
#include <Arduino.h>

// ADC1 channel order from soc/adc_channel.h, LEDC order from TuyaOpen tkl_pwm.c.
static const uint8_t adcPins[] = {0, 1, 2, 3, 4, 5, 6};
// Keep LEDC channels 0-3. The TKL routes channels 4 and 5 to flash pins 25 and 26.
static const uint8_t pwmPins[] = {18, 19, 22, 23};

#include "../esp_common/analog.inc"
#include "../esp_common/app_desc.inc"
