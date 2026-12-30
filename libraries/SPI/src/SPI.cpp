/**
 * @file SPI.cpp
 * @brief Arduino SPI implementation for TuyaOpen.
 * @copyright Copyright (c) 2021-2026 Tuya Inc. All Rights Reserved.
 */
#include "SPI.h"

extern "C" {
#include <stdlib.h>
#include <string.h>
#include "tal_log.h"
#ifdef ARDUINO_CHIP_esp32
#include "tkl_pinmux.h"
#endif
}

#if defined(ARDUINO_CHIP_T2)
extern "C" void tkl_spi_set_spic_flag(void);
#endif

using namespace arduino;

#ifdef ARDUINO_CHIP_esp32
// The ESP TKL owns one device per port and keeps the shared bus alive.
static SPIClassTuyaOpen *espDevice[TUYA_SPI_NUM_MAX] = {};
#endif

#ifndef TUYA_DEFAULT_SPI_PORT
#define TUYA_DEFAULT_SPI_PORT TUYA_SPI_NUM_0
#endif

SPIClassTuyaOpen::SPIClassTuyaOpen()
{
    TUYA_SPI_BASE_CFG_T cfg = {};

    cfg.role          = TUYA_SPI_ROLE_MASTER;
    cfg.mode          = TUYA_SPI_MODE0;
    cfg.type          = TUYA_SPI_SOFT_TYPE;
    cfg.databits      = TUYA_SPI_DATA_BIT8;
    cfg.bitorder      = TUYA_SPI_ORDER_LSB2MSB;
    cfg.freq_hz       = SPI_DEFAULT_CLOCK;
    cfg.spi_dma_flags = 1;

    _spiConfigInitAlwaysInline(TUYA_DEFAULT_SPI_PORT, cfg);
}

SPIClassTuyaOpen::SPIClassTuyaOpen(TUYA_SPI_NUM_E port)
{
    TUYA_SPI_BASE_CFG_T cfg = {};

    cfg.role          = TUYA_SPI_ROLE_MASTER;
    cfg.mode          = TUYA_SPI_MODE0;
    cfg.type          = TUYA_SPI_AUTO_TYPE;
    cfg.databits      = TUYA_SPI_DATA_BIT8;
    cfg.bitorder      = TUYA_SPI_ORDER_LSB2MSB; // TODO: T2->TUYA_SPI_ORDER_LSB2MSB?
    cfg.freq_hz       = SPI_DEFAULT_CLOCK;
    cfg.spi_dma_flags = 1;

    _spiConfigInitAlwaysInline(port, cfg);
}

SPIClassTuyaOpen::SPIClassTuyaOpen(TUYA_SPI_NUM_E port, TUYA_SPI_BASE_CFG_T cfg)
{
    _spiConfigInitAlwaysInline(port, cfg);

#if defined(ARDUINO_CHIP_T2)
    tkl_spi_set_spic_flag();
#endif
}

SPIClassTuyaOpen::~SPIClassTuyaOpen()
{
    end();
}

void SPIClassTuyaOpen::begin()
{
    begin(-1);
    return;
}

void SPIClassTuyaOpen::begin(int csPin)
{
    end();
    _allowDefault = true;
    _csPin        = csPin;
#ifdef ARDUINO_CHIP_esp32
    // Disable per-transfer hardware CS. The client owns CS across transfers
    // unless begin(pin) asks this wrapper to assert it for the transaction.
#ifdef PIN_SPI0_MISO
    if (_port == TUYA_SPI_NUM_0) {
        // ESP TKL maps pin 0 to an unconnected signal. Keep the Arduino
        // sentinel for write-only panels so GPIO0 remains available as a key.
        tkl_io_pinmux_config(PIN_SPI0_MISO == 0xFF ? 0 : PIN_SPI0_MISO, TUYA_SPI0_MISO);
        tkl_io_pinmux_config(PIN_SPI0_MOSI, TUYA_SPI0_MOSI);
        tkl_io_pinmux_config(PIN_SPI0_SCK, TUYA_SPI0_CLK);
        tkl_io_pinmux_config(0, TUYA_SPI0_CS);
    }
#endif
#ifdef PIN_SPI1_MISO
    if (_port == TUYA_SPI_NUM_1) {
        tkl_io_pinmux_config(PIN_SPI1_MISO, TUYA_SPI1_MISO);
        tkl_io_pinmux_config(PIN_SPI1_MOSI, TUYA_SPI1_MOSI);
        tkl_io_pinmux_config(PIN_SPI1_SCK, TUYA_SPI1_CLK);
        tkl_io_pinmux_config(0, TUYA_SPI1_CS);
    }
#endif
#endif

    if (-1 != _csPin) {
        pinMode(_csPin, OUTPUT);
        digitalWrite(_csPin, HIGH);
        _cfg.type = TUYA_SPI_SOFT_TYPE;
    }
}

void SPIClassTuyaOpen::end()
{
    endTransaction();
#ifdef ARDUINO_CHIP_esp32
    if (static_cast<unsigned>(_port) < TUYA_SPI_NUM_MAX && espDevice[_port] == this) {
        tkl_spi_deinit(_port);
        espDevice[_port] = nullptr;
    }
#endif
    _allowDefault = false;
}

bool SPIClassTuyaOpen::ensureTransaction()
{
    if (!_isBeginTransaction && _allowDefault) {
        beginTransaction(SPISettings());
        _implicit = _isBeginTransaction;
    }
    return _isBeginTransaction;
}

void SPIClassTuyaOpen::beginTransaction(SPISettings settings)
{
    OPERATE_RET rt = OPRT_OK;

    if (_implicit)
        endTransaction();
    if (_isBeginTransaction) {
        return;
    }

#ifdef ARDUINO_CHIP_esp32
    if (static_cast<unsigned>(_port) >= TUYA_SPI_NUM_MAX)
        return;
    auto &device = espDevice[_port];
    if (device && device->_isBeginTransaction)
        return;
    const auto previous = _cfg;
#endif
    _cfg.freq_hz = settings.getClockFreq();

    switch (settings.getDataMode()) {
    case SPI_MODE0: {
        _cfg.mode = TUYA_SPI_MODE0;
    } break;
    case SPI_MODE1: {
        _cfg.mode = TUYA_SPI_MODE1;
    } break;
    case SPI_MODE2: {
        _cfg.mode = TUYA_SPI_MODE2;
    } break;
    case SPI_MODE3: {
        _cfg.mode = TUYA_SPI_MODE3;
    } break;
    default:
        break;
    }

    _cfg.bitorder = (settings.getBitOrder() == LSBFIRST) ? (TUYA_SPI_ORDER_LSB2MSB) : (TUYA_SPI_ORDER_MSB2LSB);

#ifdef ARDUINO_CHIP_esp32
    if (device && (device != this || previous.freq_hz != _cfg.freq_hz || previous.mode != _cfg.mode ||
                   previous.bitorder != _cfg.bitorder)) {
        tkl_spi_deinit(_port);
        device = nullptr;
    }
    if (!device)
#endif
        rt = tkl_spi_init(_port, &_cfg);
    if (OPRT_OK != rt) {
        _allowDefault = false;
        PR_ERR("spi[%d] init fail, %d", _port, rt);
        return;
    }
#ifdef ARDUINO_CHIP_esp32
    device = this;
#endif
    _isBeginTransaction = true;

    if (-1 != _csPin) {
        digitalWrite(_csPin, LOW);
    }
}

void SPIClassTuyaOpen::endTransaction(void)
{
    if (!_isBeginTransaction) {
        return;
    }
    _isBeginTransaction = false;
    _implicit           = false;

#ifndef ARDUINO_CHIP_esp32
    tkl_spi_deinit(_port);
#endif

    if (-1 != _csPin) {
        digitalWrite(_csPin, HIGH);
    }
}

uint8_t SPIClassTuyaOpen::transfer(uint8_t data)
{
    if (!ensureTransaction())
        return 0;
#if defined(ARDUINO_CHIP_LN882H)
    tkl_spi_send(_port, &data, 1);
    return 0;
#else
    uint8_t out = 0;
    return tkl_spi_transfer(_port, &data, &out, 1) == OPRT_OK ? out : 0;
#endif
}

uint16_t SPIClassTuyaOpen::transfer16(uint16_t data)
{
    if (!ensureTransaction())
        return 0;
    const bool msb   = _cfg.bitorder == TUYA_SPI_ORDER_MSB2LSB;
    uint8_t    tx[2] = {uint8_t(data >> (msb ? 8 : 0)), uint8_t(data >> (msb ? 0 : 8))};
#if defined(ARDUINO_CHIP_LN882H)
    tkl_spi_send(_port, tx, sizeof(tx));
    return 0;
#else
    uint8_t rx[2] = {};
    if (tkl_spi_transfer(_port, tx, rx, sizeof(tx)) != OPRT_OK)
        return 0;
    return msb ? (rx[0] << 8) | rx[1] : (rx[1] << 8) | rx[0];
#endif
}

bool SPIClassTuyaOpen::transferBytes(const uint8_t *tx, uint8_t *rx, size_t count)
{
#if defined(ARDUINO_CHIP_LN882H)
    return false; // No full-duplex driver.
#else
    if (!tx || !rx || tx == rx || !count || !ensureTransaction())
        return false;
    return tkl_spi_transfer(_port, const_cast<uint8_t *>(tx), rx, count) == OPRT_OK;
#endif
}

void SPIClassTuyaOpen::transfer(void *buf, size_t count)
{
    if (!buf || !count || !ensureTransaction())
        return;
#if defined(ARDUINO_CHIP_LN882H)
    // vendor-ln882h 0.0.2 has a no-op tkl_spi_transfer. Preserve TX.
    tkl_spi_send(_port, buf, count);
#else
    // DMA can still be reading TX when RX starts. Keep separate buffers
    // and preserve one CS interval, even for larger transfers.
    alignas(4) uint8_t local[64];
    uint8_t           *rx = count <= sizeof(local) ? local : static_cast<uint8_t *>(malloc(count));
    if (!rx) {
        PR_ERR("SPI RX allocation failed");
        return;
    }
    if (transferBytes(static_cast<const uint8_t *>(buf), rx, count))
        memcpy(buf, rx, count);
    if (rx != local)
        free(rx);
#endif
}

SPIClassTuyaOpen SPI(TUYA_DEFAULT_SPI_PORT);
