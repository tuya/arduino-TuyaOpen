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

// The Arduino Serial port is independent of the SDK boot console.
#if defined(ARDUINO_CHIP_esp32s3)
#if !defined(CONFIG_IDF_TARGET_ESP32S3) || (defined(TUYA_PSRAM_none) == defined(CONFIG_SPIRAM)) ||                     \
    (defined(TUYA_PSRAM_opi) != defined(CONFIG_SPIRAM_MODE_OCT)) ||                                                    \
    (defined(TUYA_PSRAM_qspi) != defined(CONFIG_SPIRAM_MODE_QUAD))
#error ESP32-S3 PSRAM selection does not match the installed SDK
#endif
#if !defined(CONFIG_ESP_CONSOLE_UART) || !defined(CONFIG_ESP_CONSOLE_SECONDARY_USB_SERIAL_JTAG)
#error ESP32-S3 requires the UART0 SDK with secondary USB Serial/JTAG
#endif
#if defined(TUYA_CONSOLE_usb) == defined(TUYA_CONSOLE_uart)
#error Select exactly one ESP32-S3 Serial transport
#endif
#endif
