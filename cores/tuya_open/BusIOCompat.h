/**
 * @file BusIOCompat.h
 * @brief Select portable GPIO for Adafruit BusIO on TuyaOpen ARM boards.
 * @copyright Copyright (c) 2021-2026 Tuya Inc. All Rights Reserved.
 */
#pragma once

// Applied after Arduino library discovery. BusIO 1.17.4 assumes every ARM
// port exposes GPIO registers. Its class layout depends on that choice, so
// the sketch and the library must see the same header, even for quoted includes.
#if defined(__arm__) && defined(ARDUINO_ARCH_TUYA_OPEN) && defined(__has_include)
#if __has_include(<Adafruit_SPIDevice.h>) && __has_include(<SPI.h>)
// Load the dependencies with the real target macros before isolating BusIO.
#include <Arduino.h>
#include <SPI.h>
#pragma push_macro("__arm__")
#undef __arm__
#include <Adafruit_SPIDevice.h>
#pragma pop_macro("__arm__")
#endif
#endif
