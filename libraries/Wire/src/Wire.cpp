/**
 * @file Wire.cpp
 * @brief I2C controller configuration and buffered transfers.
 * @copyright Copyright (c) 2021-2026 Tuya Inc. All Rights Reserved.
 */

#include "Wire.h"

#include "tuya_cloud_types.h"
#include "tal_memory.h"

#include "tkl_pinmux.h"
#include "tkl_i2c.h"

TwoWire::TwoWire(uint8_t port)
    : _i2cPort(port), _clkHz(100000), _rxBuffer(nullptr), _rxIndex(0), _rxLength(0), _txBuffer(nullptr), _txLength(0),
      _txAddress(0), _timeOutMillis(50)
{
}

TwoWire::~TwoWire()
{
    end();
}

void TwoWire::setClock(uint32_t freq)
{
    if (freq == _clkHz)
        return;
    if (!_isBegin) {
        _clkHz = freq;
        return;
    }
    // On ESP, tkl_i2c_init updates the shared bus device configuration.
    // Deinitializing it would also disconnect board peripherals.
#ifndef ARDUINO_CHIP_esp32
    if (tkl_i2c_deinit(static_cast<TUYA_I2C_NUM_E>(_i2cPort)) != OPRT_OK)
        return;
#endif
    if (configure(freq)) {
        _clkHz = freq;
    } else if (!configure(_clkHz)) {
        _isBegin = false;
        freeWireBuffer();
    }
}

bool TwoWire::setSDA(pin_size_t sda)
{
    if (_isBegin || sda == 0xFF)
        return false;
#ifdef ARDUINO_CHIP_LN882H
    if (sda != SDA)
        return false;
#endif
    _sda = sda;
    return true;
}

bool TwoWire::setSCL(pin_size_t scl)
{
    if (_isBegin || scl == 0xFF)
        return false;
#ifdef ARDUINO_CHIP_LN882H
    if (scl != SCL)
        return false;
#endif
    _scl = scl;
    return true;
}

bool TwoWire::begin(pin_size_t sda, pin_size_t scl, uint32_t freq)
{
    if (_isBegin)
        return _sda == sda && _scl == scl && _clkHz == freq;
    const auto previous = _sda;
    if (sda == scl || !setSDA(sda) || !setSCL(scl)) {
        _sda = previous;
        return false;
    }
    _clkHz = freq;
    begin();
    return _isBegin;
}

void TwoWire::begin()
{
    if (_isBegin || _i2cPort >= TUYA_I2C_NUM_MAX || _i2cPort > 1 || _sda == _scl || _sda == 0xFF || _scl == 0xFF)
        return;
    if (!setBufferSize(_bufferSize ? _bufferSize : WIRE_BUFFER_SIZE))
        return;

#ifndef ARDUINO_CHIP_LN882H
    // LN882H configures fixed pins in tkl_i2c_init and has no pinmux function.
    tkl_io_pinmux_config(_scl, _i2cPort ? TUYA_IIC1_SCL : TUYA_IIC0_SCL);
    tkl_io_pinmux_config(_sda, _i2cPort ? TUYA_IIC1_SDA : TUYA_IIC0_SDA);
#endif
    _isBegin = configure(_clkHz);
    if (!_isBegin)
        freeWireBuffer();
}

bool TwoWire::configure(uint32_t freq)
{
    TUYA_IIC_BASE_CFG_T i2cCfg = {};
    i2cCfg.role                = TUYA_IIC_MODE_MASTER;
    i2cCfg.addr_width          = TUYA_IIC_ADDRESS_7BIT;
    switch (freq) {
    case 400000:
        i2cCfg.speed = TUYA_IIC_BUS_SPEED_400K;
        break;
    case 1000000:
        i2cCfg.speed = TUYA_IIC_BUS_SPEED_1M;
        break;
    case 3400000:
        i2cCfg.speed = TUYA_IIC_BUS_SPEED_3_4M;
        break;
    default:
        i2cCfg.speed = TUYA_IIC_BUS_SPEED_100K;
        break;
    }

    return tkl_i2c_init(static_cast<TUYA_I2C_NUM_E>(_i2cPort), &i2cCfg) == OPRT_OK;
}

void TwoWire::begin(uint8_t address)
{
    _txAddress = address;
    begin();
}

void TwoWire::end()
{
    freeWireBuffer();
    if (!_isBegin)
        return;

    tkl_i2c_deinit(static_cast<TUYA_I2C_NUM_E>(_i2cPort));
    _isBegin = 0;
}

void TwoWire::beginTransmission(uint8_t address)
{
    _txAddress = address;
    _overflow  = false;
    _txLength  = 0;
}

uint8_t TwoWire::endTransmission(bool stopBit)
{
    int rt = OPRT_OK;

    if (!_isBegin) {
        return 4; // other error
    }

    if (nullptr == _txBuffer) {
        Serial.println("TX buffer not allocated");
        return 4;
    }

    if (_overflow)
        return 1; // Never transmit a truncated command.
    rt = tkl_i2c_master_send(static_cast<TUYA_I2C_NUM_E>(_i2cPort), _txAddress, _txBuffer, _txLength, !stopBit);

    return ((OPRT_OK == rt) ? 0 : 4);
}

uint8_t TwoWire::endTransmission(void)
{
    return endTransmission(true);
}

size_t TwoWire::requestFrom(uint8_t address, size_t len, bool stopBit)
{
    int rt = OPRT_OK;

    if (!_isBegin || _rxBuffer == nullptr || _txBuffer == nullptr) {
        Serial.println("NULL buffer pointer");
        return 0;
    }

    _rxIndex  = 0;
    _rxLength = 0;

    len = (len > _bufferSize) ? _bufferSize : len;

    rt = tkl_i2c_master_receive(static_cast<TUYA_I2C_NUM_E>(_i2cPort), address, _rxBuffer, len, !stopBit);
    if (OPRT_OK != rt) {
        return 0;
    }
    _rxLength = len;

    return len;
}

size_t TwoWire::requestFrom(uint8_t address, size_t len)
{
    return requestFrom(address, len, true);
}

size_t TwoWire::write(uint8_t data)
{
    if (_txBuffer == nullptr) {
        Serial.println("NULL TX buffer pointer");
        return 0;
    }
    if (_txLength >= _bufferSize) {
        _overflow = true;
        return 0;
    }
    _txBuffer[_txLength++] = data;
    return 1;
}

size_t TwoWire::write(const uint8_t *data, size_t quantity)
{
    for (size_t i = 0; i < quantity; ++i) {
        if (!write(data[i])) {
            return i;
        }
    }
    return quantity;
}

int TwoWire::available()
{
    if (_rxBuffer == nullptr) {
        Serial.println("NULL RX buffer pointer");
        return 0;
    }
    return _rxLength - _rxIndex;
}

int TwoWire::read()
{
    int value = -1;
    if (_rxBuffer == nullptr) {
        Serial.println("NULL RX buffer pointer");
        return value;
    }
    if (_rxIndex < _rxLength) {
        value = _rxBuffer[_rxIndex++];
    }
    return value;
}

int TwoWire::peek()
{
    int value = -1;
    if (_rxBuffer == nullptr) {
        Serial.println("NULL RX buffer pointer");
        return value;
    }
    if (_rxIndex < _rxLength) {
        value = _rxBuffer[_rxIndex];
    }
    return value;
}

void TwoWire::flush()
{
    _rxIndex  = 0;
    _rxLength = 0;
    _txLength = 0;
}

void TwoWire::onReceive(void (*)(int))
{
    // Not support slave mode
}

void TwoWire::onRequest(void (*)(void))
{
    // Not support slave mode
}

size_t TwoWire::setBufferSize(size_t bSize)
{
    if (bSize == 0) {
        freeWireBuffer();
        return 0;
    }

    if (_bufferSize == bSize && _txBuffer && _rxBuffer)
        return bSize;
    auto rx = static_cast<uint8_t *>(tal_malloc(bSize));
    if (!rx)
        return 0;
    auto tx = static_cast<uint8_t *>(tal_malloc(bSize));
    if (!tx) {
        tal_free(rx);
        return 0;
    }
    freeWireBuffer();
    _rxBuffer   = rx;
    _txBuffer   = tx;
    _bufferSize = bSize;
    return bSize;
}

void TwoWire::freeWireBuffer()
{
    if (_rxBuffer)
        tal_free(_rxBuffer);
    if (_txBuffer)
        tal_free(_txBuffer);
    _rxBuffer = _txBuffer = nullptr;
    _bufferSize = _rxIndex = _rxLength = _txLength = 0;
    _overflow                                      = false;
}

#ifndef TUYA_DEFAULT_WIRE_PORT
#define TUYA_DEFAULT_WIRE_PORT 0
#endif
TwoWire Wire(TUYA_DEFAULT_WIRE_PORT);
