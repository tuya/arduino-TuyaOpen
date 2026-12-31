/**
 * @file acceptance.cpp
 * @brief Simulate a serial session with the acceptance sketch.
 * @copyright Copyright (c) 2021-2026 Tuya Inc. All Rights Reserved.
 */
// Run the actual acceptance sketch with an in-memory serial connection.
#include <cstdio>
#include <cstdlib>
#include <cstdint>
#include <iostream>
#include <sstream>
#include <cstring>
#include <string>
#ifndef TUYA_BOARD_HAS_SPI_LOOPBACK
#define TUYA_BOARD_HAS_SPI_LOOPBACK 1
#endif
#ifndef TUYA_BOARD_HAS_I2C
#define TUYA_BOARD_HAS_I2C 1
#endif
#ifdef ARDUINO_CHIP_esp32
#define BOARD_NAME           "ESP32S3"
#define ARDUINO_CHIP_esp32s3 1
enum { ESP_OK, ESP_PARTITION_TYPE_APP, ESP_PARTITION_SUBTYPE_APP_OTA_0, ESP_PARTITION_SUBTYPE_APP_OTA_1 };
constexpr uint32_t TUYA_FLASH_MB       = 4;
constexpr uint32_t TUYA_OTA_SLOT_BYTES = 0x180000;
constexpr uint32_t TUYA_OTA0_OFFSET = 0x10000, TUYA_OTA1_OFFSET = 0x190000;
constexpr uint32_t TUYA_OTA0_BYTES = TUYA_OTA_SLOT_BYTES, TUYA_OTA1_BYTES = TUYA_OTA_SLOT_BYTES;
struct Partition {
    uint32_t address, size;
};
int              esp_flash_get_physical_size(void *, uint32_t *);
const Partition *esp_partition_find_first(int, int, const char *);
size_t           esp_psram_get_size();
#else
#define BOARD_NAME "T2"
#endif
struct Console {
    void begin(int) {}
    int  available() { return std::cin.peek() != EOF; }
    int  read() { return std::cin.get(); }
    void print(const char *s) { std::cout << s; }
    void println(const char *s) { std::cout << s << '\n'; }
} Serial;
enum { SCK, MISO, MOSI, MSBFIRST, SPI_MODE0 };
const int     OPRT_OK = 0;
unsigned long elapsed;
unsigned long millis()
{
    return elapsed;
}
void delay(unsigned ms)
{
    elapsed += ms;
}
struct SPISettings {
    SPISettings(int, int, int) {}
};
struct Spi {
    void begin() {}
    void beginTransaction(SPISettings) {}
    int  transfer(int value) { return value; }
    int  transfer16(int value) { return value; }
    bool transferBytes(const uint8_t *, uint8_t *, size_t);
    void endTransaction() {}
    void end() {}
} SPI;
struct Bus {
    unsigned address;
    void     begin() {}
    void     beginTransmission(unsigned a) { address = a; }
    int      endTransmission() { return address == 60 ? 0 : 4; }
    void     end() {}
} Wire;
struct Network {
    int  scanNetworks() { return 1; }
    void scanDelete() {}
} WiFi;
struct tuya_iot_license_t {
};
struct Cloud {
    int readBoardLicense(tuya_iot_license_t *) { return 0; }
} TuyaIoT;
#include "BoardSelfTest.ino"
bool Spi::transferBytes(const uint8_t *tx, uint8_t *rx, size_t len)
{
    if (!strcmp(runId, "noop"))
        return true;
    memcpy(rx, tx, len);
    return strcmp(runId, "spierr") != 0;
}
#ifdef ARDUINO_CHIP_esp32
// The serial request ID chooses the simulated Flash layout.
int esp_flash_get_physical_size(void *, uint32_t *capacity)
{
    *capacity = strcmp(runId, "small") == 0 ? 0x200000 : 0x400000;
    return ESP_OK;
}
const Partition *esp_partition_find_first(int, int subtype, const char *)
{
    static const Partition first{0x10000, TUYA_OTA_SLOT_BYTES};
    static Partition       second;
    if (subtype == ESP_PARTITION_SUBTYPE_APP_OTA_0)
        return &first;
    if (!strcmp(runId, "missing"))
        return nullptr;
    second = {0x190000, TUYA_OTA_SLOT_BYTES};
    if (!strcmp(runId, "shifted"))
        second.address += 0x10000;
    if (!strcmp(runId, "overlap"))
        second.address -= 0x10000;
    if (!strcmp(runId, "wrongsize"))
        second.size -= 0x10000;
    if (!strcmp(runId, "overflow"))
        second.address = 0x300000;
    return &second;
}
size_t esp_psram_get_size()
{
    return strcmp(runId, "noram") == 0 ? 0 : 0x800000;
}
#endif
int main()
{
    setup();
    loop();
}
