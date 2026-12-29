/**
 * @file flash.h
 * @brief Arduino flash capacity selection for ESP-IDF headers.
 * @copyright Copyright (c) 2021-2026 Tuya Inc. All Rights Reserved.
 */
#pragma once
#include "sdkconfig.h"

// Keep the SDK headers seen by the sketch in sync with the selected OTA table.
#undef CONFIG_ESPTOOLPY_FLASHSIZE
#undef CONFIG_ESPTOOLPY_FLASHSIZE_4MB
#undef CONFIG_ESPTOOLPY_FLASHSIZE_8MB
#undef CONFIG_ESPTOOLPY_FLASHSIZE_16MB
#if TUYA_FLASH_MB == 4
#define CONFIG_ESPTOOLPY_FLASHSIZE     "4MB"
#define CONFIG_ESPTOOLPY_FLASHSIZE_4MB 1
#elif TUYA_FLASH_MB == 8
#define CONFIG_ESPTOOLPY_FLASHSIZE     "8MB"
#define CONFIG_ESPTOOLPY_FLASHSIZE_8MB 1
#elif TUYA_FLASH_MB == 16
#define CONFIG_ESPTOOLPY_FLASHSIZE      "16MB"
#define CONFIG_ESPTOOLPY_FLASHSIZE_16MB 1
#else
#error Unsupported TuyaOpen flash size
#endif

// Each S3 menu combination has a separately built SDK. Never mask an
// incompatible memory bus or console by redefining its Kconfig options.
#if defined(ARDUINO_CHIP_esp32s3)
#if !defined(CONFIG_IDF_TARGET_ESP32S3) || (defined(TUYA_PSRAM_none) == defined(CONFIG_SPIRAM)) ||                     \
    (defined(TUYA_PSRAM_opi) != defined(CONFIG_SPIRAM_MODE_OCT)) ||                                                    \
    (defined(TUYA_PSRAM_qspi) != defined(CONFIG_SPIRAM_MODE_QUAD))
#error ESP32-S3 PSRAM selection does not match the installed SDK
#endif
#if (defined(TUYA_CONSOLE_usb) != defined(CONFIG_ESP_CONSOLE_USB_SERIAL_JTAG)) ||                                      \
    (defined(TUYA_CONSOLE_uart) != defined(CONFIG_ESP_CONSOLE_UART))
#error ESP32-S3 console selection does not match the installed SDK
#endif
#endif
