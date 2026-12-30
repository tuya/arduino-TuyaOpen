/**
 * @file Arduino.h
 * @brief Arduino core entry point and pin aliases.
 * @copyright Copyright (c) 2021-2026 Tuya Inc. All Rights Reserved.
 */
#ifndef ARDUINO_H
#define ARDUINO_H

#include "pins_arduino.h"
#include "api/ArduinoAPI.h"

#define TUYA_BOARD_HAS_LED    (LED_BUILTIN != 0xFF)
#define TUYA_BOARD_HAS_BUTTON (BUTTON_BUILTIN != 0xFF)

#if defined(__cplusplus) && !defined(c_plusplus)

using namespace arduino;

#if (defined(ARDUINO_CHIP_T2) || defined(ARDUINO_CHIP_T3)) && defined(__STRICT_ANSI__)
// newlib provides strnlen but hides its declaration in the SDK's strict C++11 mode.
// Enabling GNU extensions globally conflicts with the vendor's lwIP typedefs.
extern "C" size_t strnlen(const char *, size_t);
#endif

// Arduino interrupts use the same GPIO numbering as the variant.
#define digitalPinToInterrupt(pin) (pin)

#if defined(PIN_SPI0_MISO)
static const uint8_t MISO = PIN_SPI0_MISO;
static const uint8_t MOSI = PIN_SPI0_MOSI;
static const uint8_t SS   = PIN_SPI0_CS;
#ifdef PIN_SPI0_SCK
static const uint8_t SCK = PIN_SPI0_SCK;
#else
static const uint8_t SCK = 0xFF; // XH WB5E has no declared SCK on SPI0.
#endif
#elif defined(PIN_SPI1_MISO)
static const uint8_t MISO = PIN_SPI1_MISO;
static const uint8_t MOSI = PIN_SPI1_MOSI;
static const uint8_t SCK  = PIN_SPI1_SCK;
static const uint8_t SS   = 0xFF; // Waveshare SD CS is on an IO expander.
#endif

#include "SerialUART.h"
#define Serial _SerialUART0_

#endif // __cplusplus

#endif // ARDUINO_H
