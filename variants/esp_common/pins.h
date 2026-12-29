/**
 * @file pins.h
 * @brief Shared ESP analog and serial declarations.
 * @copyright Copyright (c) 2021-2026 Tuya Inc. All Rights Reserved.
 */
#pragma once

#include <stdint.h>
#include "tuya_cloud_types.h"

#if defined(__cplusplus)
extern "C" {
#endif

// adc
#define TUYA_ADC_INVALID_VALUE (0xFFu)

TUYA_ADC_NUM_E      adcPinToNum(uint8_t pin);
uint8_t             adcPinToChannel(uint8_t pin);
TUYA_ADC_BASE_CFG_T adcCfgGet(uint8_t pin);

// pwm
TUYA_PWM_NUM_E      pwmPinToNum(uint8_t pin);
TUYA_PWM_BASE_CFG_T pwmCfgGet(uint8_t pin);

#define SPI_DEFAULT_CLOCK (8000000u)
static const uint8_t defaultSerial = 0;

#if defined(__cplusplus)
}
#endif
