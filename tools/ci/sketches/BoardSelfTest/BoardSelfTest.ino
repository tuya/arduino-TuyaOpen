/**
 * @file BoardSelfTest.ino
 * @brief Serial-controlled release checks for test boards.
 * @copyright Copyright (c) 2021-2026 Tuya Inc. All Rights Reserved.
 */
// Release fixture. Does nothing to external pins until the host requests a test.
#include <Arduino.h>
#include <Wire.h>
#include <SPI.h>
#include <TuyaIoT.h>
#include <WiFi.h>
#ifdef ARDUINO_CHIP_esp32
#include "esp_flash.h"
#include "esp_partition.h"
#ifdef CONFIG_SPIRAM
#include "esp_psram.h"
#endif
#endif

static char runId[17];

static void report(const char *name, bool passed)
{
    Serial.print("@test ");
    Serial.print(runId);
    Serial.print(" ");
    Serial.print(name);
    Serial.println(passed ? " PASS" : " FAIL");
}

static bool memoryTest()
{
    auto p = static_cast<volatile uint8_t *>(malloc(1024));
    if (!p)
        return false;
    for (int i = 0; i < 1024; ++i)
        p[i] = uint8_t(i ^ 0x55);
    bool ok = true;
    for (int i = 0; i < 1024; ++i)
        ok &= p[i] == uint8_t(i ^ 0x55);
    free(const_cast<uint8_t *>(p));
    return ok;
}

#ifdef ARDUINO_CHIP_esp32
static bool storageTest()
{
    uint32_t capacity = 0;
    if (esp_flash_get_physical_size(nullptr, &capacity) != ESP_OK || capacity < TUYA_FLASH_MB * 1024u * 1024u)
        return false;
    const auto a = esp_partition_find_first(ESP_PARTITION_TYPE_APP, ESP_PARTITION_SUBTYPE_APP_OTA_0, nullptr);
    const auto b = esp_partition_find_first(ESP_PARTITION_TYPE_APP, ESP_PARTITION_SUBTYPE_APP_OTA_1, nullptr);
    return a && b && a->size == TUYA_OTA_SLOT_BYTES && b->size == TUYA_OTA_SLOT_BYTES &&
           a->address + a->size <= b->address && b->address + b->size <= capacity;
}
#endif

static bool loopback()
{
#if defined(ARDUINO_CHIP_LN882H)
    return false;
#else
    if (SCK == 0xff || MISO == 0xff || MOSI == 0xff)
        return false;
    SPI.begin();
    SPI.beginTransaction(SPISettings(1000000, MSBFIRST, SPI_MODE0));
    bool          ok             = SPI.transfer(0xa5) == 0xa5 && SPI.transfer16(0x1234) == 0x1234;
    const uint8_t tx[]           = {0x96, 0x27, 0x5a, 0xf0};
    uint8_t       rx[sizeof(tx)] = {};
    const bool    transferred    = SPI.transferBytes(tx, rx, sizeof(tx));
    SPI.endTransaction();
    SPI.end();
    return ok && transferred && memcmp(rx, tx, sizeof(tx)) == 0;
#endif
}

static void runTests(unsigned flags, unsigned address)
{
    Serial.print("@test ");
    Serial.print(runId);
    Serial.print(" BEGIN ");
    Serial.println(BOARD_NAME);

    unsigned long start = millis();
    delay(100);
    unsigned long elapsed = millis() - start;
    report("clock", elapsed >= 80 && elapsed <= 300);
    report("memory", memoryTest());
#ifdef ARDUINO_CHIP_esp32
    report("storage", storageTest());
#ifdef ARDUINO_CHIP_esp32s3
#if !defined(CONFIG_SPIRAM)
    report("psram_none", true);
#elif defined(CONFIG_SPIRAM_MODE_OCT)
    report("psram_opi", esp_psram_get_size() > 0);
#elif defined(CONFIG_SPIRAM_MODE_QUAD)
    report("psram_qspi", esp_psram_get_size() > 0);
#else
#error Unknown ESP32-S3 PSRAM mode
#endif
#endif
#endif
    if (flags & 1) {
        tuya_iot_license_t license = {};
        report("license", TuyaIoT.readBoardLicense(&license) == OPRT_OK);
    }
    if (flags & 2) {
        int count = WiFi.scanNetworks();
        WiFi.scanDelete();
        report("wifi", count > 0);
    }
    if (flags & 4)
        report("spi", loopback());
    if (address >= 8 && address <= 119) {
        Wire.begin();
        Wire.beginTransmission(address);
        report("i2c", Wire.endTransmission() == 0);
        Wire.end();
    }
    Serial.print("@test ");
    Serial.print(runId);
    Serial.println(" END");
}

void setup()
{
    Serial.begin(115200);
}

void loop()
{
    static char   command[80];
    static size_t n;
    while (Serial.available()) {
        int c = Serial.read();
        if (c < 0)
            break;
        if (c == '\n') {
            unsigned flags, address;
            command[n] = 0;
            if (sscanf(command, "TEST " BOARD_NAME " %16s %u %u", runId, &flags, &address) == 3)
                runTests(flags, address);
            n = 0;
        } else if (n < sizeof(command) - 1) {
            command[n++] = char(c);
        }
    }
    delay(5);
}
