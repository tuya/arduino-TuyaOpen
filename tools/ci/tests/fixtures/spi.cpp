/**
 * @file spi.cpp
 * @brief Verify SPI transaction and transfer behavior.
 * @copyright Copyright (c) 2021-2026 Tuya Inc. All Rights Reserved.
 */
// Drive the real SPI wrapper and S3 variant with a synchronous TKL loopback.
#include <cassert>
#include <cstring>
#include <cstdint>
using TUYA_ADC_NUM_E      = int;
using TUYA_PWM_NUM_E      = int;
using TUYA_ADC_BASE_CFG_T = int;
using TUYA_PWM_BASE_CFG_T = int;
#include "pins_arduino.h"

using OPERATE_RET    = int;
using TUYA_SPI_NUM_E = int;
enum {
    OPRT_OK,
    TUYA_SPI_ROLE_MASTER,
    TUYA_SPI_MODE0,
    TUYA_SPI_MODE1,
    TUYA_SPI_MODE2,
    TUYA_SPI_MODE3,
    TUYA_SPI_SOFT_TYPE,
    TUYA_SPI_AUTO_TYPE,
    TUYA_SPI_DATA_BIT8,
    TUYA_SPI_ORDER_LSB2MSB,
    TUYA_SPI_ORDER_MSB2LSB,
    OUTPUT,
    LOW,
    HIGH,
    LSBFIRST,
    SPI_MODE0,
    SPI_MODE1,
    SPI_MODE2,
    SPI_MODE3
};
enum { TUYA_SPI_NUM_0, TUYA_SPI_NUM_1, TUYA_SPI_NUM_MAX };
enum {
    TUYA_SPI0_MISO,
    TUYA_SPI0_MOSI,
    TUYA_SPI0_CLK,
    TUYA_SPI0_CS,
    TUYA_SPI1_MISO,
    TUYA_SPI1_MOSI,
    TUYA_SPI1_CLK,
    TUYA_SPI1_CS
};
struct TUYA_SPI_BASE_CFG_T {
    int role, mode, type, databits, bitorder, freq_hz, spi_dma_flags;
};
namespace arduino
{
struct SPISettings {
    int clock = 4000000;
    int getClockFreq() const { return clock; }
    int getBitOrder() const { return LSBFIRST; }
    int getDataMode() const { return SPI_MODE0; }
};
struct HardwareSPI {
    virtual void usingInterrupt(int)           = 0;
    virtual void notUsingInterrupt(int)        = 0;
    virtual void beginTransaction(SPISettings) = 0;
    virtual void endTransaction()              = 0;
    virtual void attachInterrupt()             = 0;
    virtual void detachInterrupt()             = 0;
};
} // namespace arduino
#define PR_ERR(...)
static int pins[8], active = -1, status, initError, calls, starts;
void       tkl_io_pinmux_config(int pin, int function)
{
    pins[function] = pin;
}
int tkl_spi_init(int port, TUYA_SPI_BASE_CFG_T *)
{
    assert(active == -1);
    ++starts;
    if (initError)
        return -1;
    active = port;
    return OPRT_OK;
}
void tkl_spi_deinit(int port)
{
    assert(port == active);
    active = -1;
}
int tkl_spi_transfer(int port, void *tx, void *rx, size_t length)
{
    assert(port == active);
    ++calls;
    assert(rx != tx);
    for (size_t i = 0; i < length; ++i)
        static_cast<uint8_t *>(rx)[i] = static_cast<uint8_t *>(tx)[i] ^ 0xff;
    return status;
}
void tkl_spi_send(int, void *, size_t) {}
int  csWrites;
void digitalWrite(int pin, int level)
{
    assert(pin == 8);
    assert(level == (csWrites == 1 ? LOW : HIGH));
    ++csWrites;
}
void pinMode(int, int) {}
#include "SPI.cpp"

int main()
{
    for (int &pin : pins)
        pin = -1;
    SPI.begin();
    assert(SPI.transfer(0x04) == 0xfb); // begin() alone selects defaults
    SPI.beginTransaction(SPISettings());
#ifdef ARDUINO_XTEINK_X4_PRO
    assert(active == 0 && PIN_SPI0_MISO == 0xFF && pins[TUYA_SPI0_MISO] == 0);
    assert(pins[TUYA_SPI0_MOSI] == 11 && pins[TUYA_SPI0_CLK] == 12 && pins[TUYA_SPI0_CS] == 0);
#elif defined(ARDUINO_WAVESHARE_ESP32S3_AMOLED_18)
    assert(active == 1 && pins[TUYA_SPI0_CLK] == -1);
    assert(pins[TUYA_SPI1_MISO] == 3 && pins[TUYA_SPI1_MOSI] == 1);
    assert(pins[TUYA_SPI1_CLK] == 2 && pins[TUYA_SPI1_CS] == 0);
#else
    assert(active == 0 && pins[TUYA_SPI0_CLK] == PIN_SPI0_SCK && pins[TUYA_SPI0_CS] == 0 && pins[TUYA_SPI1_CLK] == -1);
#endif
    assert(SPI.transfer(0xab) == 0x54);
    assert(SPI.transfer16(0xbacd) == 0x4532);
    uint8_t data[280] = {1, 2, 3};
    SPI.transfer(data, sizeof(data));
    assert(data[0] == 254 && data[2] == 252 && data[279] == 255);
    SPI.transfer(nullptr, 0);
    uint8_t tx[] = {0x55, 0x22}, rx[] = {0, 0};
    assert(SPI.transferBytes(tx, rx, 2) && rx[0] == 0xaa && rx[1] == 0xdd);
    assert(!SPI.transferBytes(tx, tx, 2) && !SPI.transferBytes(nullptr, rx, 2));
    assert(!SPI.transferBytes(tx, nullptr, 2) && !SPI.transferBytes(tx, rx, 0));
    status = -1;
    SPI.transfer(data, sizeof(data));
    assert(data[0] == 254);
    assert(!SPI.transferBytes(tx, rx, 2));
    status = -1; // On error even a nonzero partial response must be discarded.
    assert(SPI.transfer(0xab) == 0 && SPI.transfer16(0xbacd) == 0);
    SPI.endTransaction();
    int first = starts;
    SPI.beginTransaction(SPISettings());
    assert(starts == first);
    SPI.endTransaction();
    SPISettings slower;
    slower.clock = 1000000;
    SPI.beginTransaction(slower);
    assert(starts == first + 1);
    SPIClassTuyaOpen peer(active);
    peer.beginTransaction(SPISettings());
    assert(starts == first + 1); // Do not disturb a live transaction.
    SPI.endTransaction();
    peer.beginTransaction(SPISettings());
    assert(starts == first + 2);
    peer.endTransaction();
    initError = 1;
    SPI.beginTransaction(SPISettings());
    int previous = calls;
    SPI.transfer(1);
    assert(calls == previous);
    initError = 0;
    SPI.beginTransaction(SPISettings());
    assert(active != -1);
    peer.end();
    assert(active != -1); // Releasing the previous owner must leave this device alone.
    SPI.endTransaction();
    assert(csWrites == 0);
    SPI.begin(8);
    SPI.beginTransaction(SPISettings());
    SPI.transfer(7);
    SPI.transfer(9);
    assert(csWrites == 2);
    SPI.endTransaction();
    assert(csWrites == 3);
    SPI.end();
    assert(active == -1);
}
