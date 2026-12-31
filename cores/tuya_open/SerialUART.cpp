/**
 * @file SerialUART.cpp
 * @brief UART ownership, configuration and buffered input.
 * @copyright Copyright (c) 2021-2026 Tuya Inc. All Rights Reserved.
 */
#include "SerialUART.h"

#if defined(ARDUINO_CHIP_esp32s3) && defined(TUYA_CONSOLE_usb)
#define TUYA_SERIAL_USB_JTAG
#include "driver/usb_serial_jtag.h"
#include "driver/usb_serial_jtag_vfs.h"

// The IDF owns the RX queue. Poll it without blocking or starting another task.
static void pollUsb(RingBufferN<256> &buffer)
{
    uint8_t data[64];
    while (buffer.availableForStore()) {
        int room     = buffer.availableForStore();
        int received = usb_serial_jtag_read_bytes(data, room < 64 ? room : 64, 0);
        if (received <= 0)
            break;
        for (int i = 0; i < received; ++i)
            buffer.store_char(data[i]);
    }
}
#endif

static SerialUART *__serialPtr[TUYA_UART_NUM_MAX] = {nullptr};

#ifndef TUYA_SERIAL_USB_JTAG
extern "C" void __uartRxCallback(TUYA_UART_NUM_E port_id)
{
    uint8_t c  = 0;
    int     rt = 0;

    if ((unsigned)port_id >= TUYA_UART_NUM_MAX)
        return;
    SerialUART *p = __serialPtr[port_id];

    if (p == nullptr) {
        return;
    }

    while (1) {
        rt = tkl_uart_read(port_id, &c, 1);
        if (rt != 1) {
            break;
        }
        p->__rxBufWrite(c);
    }

    return;
}
#endif

SerialUART::SerialUART(uint8_t id)
{
    __uartID = id;

    return;
}

SerialUART::~SerialUART()
{
    end();
}

void SerialUART::begin(unsigned long baudrate, uint16_t config)
{
    if (__uartID >= TUYA_UART_NUM_MAX || (__serialPtr[__uartID] && __serialPtr[__uartID] != this))
        return;
#ifdef TUYA_SERIAL_USB_JTAG
    // The secondary IDF console keeps the USB driver after Serial.end().
    if (__uartID != defaultSerial || ownsPort() || tal_mutex_create_init(&__mutex) != OPRT_OK)
        return;
    if (!usb_serial_jtag_is_driver_installed()) {
        usb_serial_jtag_driver_config_t cfg = USB_SERIAL_JTAG_DRIVER_CONFIG_DEFAULT();
        if (usb_serial_jtag_driver_install(&cfg) != ESP_OK) {
            tal_mutex_release(&__mutex);
            return;
        }
        usb_serial_jtag_vfs_use_driver();
    }
    __serialPtr[__uartID] = this;
#else
    end();
    TUYA_UART_BASE_CFG_T uartConfig = {};
    uartConfig.baudrate             = baudrate;

    // data bits
    switch (config & SERIAL_DATA_MASK) {
    case SERIAL_DATA_5:
        uartConfig.databits = TUYA_UART_DATA_LEN_5BIT;
        break;
    case SERIAL_DATA_6:
        uartConfig.databits = TUYA_UART_DATA_LEN_6BIT;
        break;
    case SERIAL_DATA_7:
        uartConfig.databits = TUYA_UART_DATA_LEN_7BIT;
        break;
    case SERIAL_DATA_8:
        uartConfig.databits = TUYA_UART_DATA_LEN_8BIT;
        break;
    default:
        uartConfig.databits = TUYA_UART_DATA_LEN_8BIT;
        break;
    }

    // stop bits
    switch (config & SERIAL_STOP_BIT_MASK) {
    case SERIAL_STOP_BIT_1:
        uartConfig.stopbits = TUYA_UART_STOP_LEN_1BIT;
        break;
    case SERIAL_STOP_BIT_1_5:
        uartConfig.stopbits = TUYA_UART_STOP_LEN_1_5BIT1;
        break;
    case SERIAL_STOP_BIT_2:
        uartConfig.stopbits = TUYA_UART_STOP_LEN_2BIT;
        break;
    default:
        uartConfig.stopbits = TUYA_UART_STOP_LEN_1BIT;
        break;
    }

    // parity
    switch (config & SERIAL_PARITY_MASK) {
    case SERIAL_PARITY_NONE:
        uartConfig.parity = TUYA_UART_PARITY_TYPE_NONE;
        break;
    case SERIAL_PARITY_EVEN:
        uartConfig.parity = TUYA_UART_PARITY_TYPE_EVEN;
        break;
    case SERIAL_PARITY_ODD:
        uartConfig.parity = TUYA_UART_PARITY_TYPE_ODD;
        break;
    default:
        uartConfig.parity = TUYA_UART_PARITY_TYPE_NONE;
        break;
    }

    // flowctrl
    uartConfig.flowctrl = TUYA_UART_FLOWCTRL_NONE;

    if (tal_mutex_create_init(&__mutex) != OPRT_OK)
        return;
    if (tkl_uart_init(static_cast<TUYA_UART_NUM_E>(__uartID), &uartConfig) != OPRT_OK) {
        tal_mutex_release(&__mutex);
        return;
    }
    __serialPtr[__uartID] = this;

    tkl_uart_rx_irq_cb_reg(static_cast<TUYA_UART_NUM_E>(__uartID), __uartRxCallback);
#endif
}

void SerialUART::begin(unsigned long baudrate)
{
    begin(baudrate, SERIAL_8N1);
    return;
}

void SerialUART::end()
{
    if (!ownsPort())
        return;
    __serialPtr[__uartID] = nullptr;

#ifndef TUYA_SERIAL_USB_JTAG
    tkl_uart_deinit(static_cast<TUYA_UART_NUM_E>(__uartID));
#endif
    tal_mutex_release(&__mutex);
    _rxBuffer.clear();
    return;
}

int SerialUART::__rxBufWrite(uint8_t c)
{
    if (_rxBuffer.availableForStore()) {
        _rxBuffer.store_char(c);
    }

    return 0;
}

int SerialUART::available(void)
{
    if (!ownsPort())
        return 0;
    int rt = 0;

    tal_mutex_lock(__mutex);
#ifdef TUYA_SERIAL_USB_JTAG
    pollUsb(_rxBuffer);
#endif
    rt = _rxBuffer.available();

    tal_mutex_unlock(__mutex);

    return rt;
}

int SerialUART::peek(void)
{
    if (!ownsPort())
        return -1;
    int rt = 0;

    tal_mutex_lock(__mutex);
#ifdef TUYA_SERIAL_USB_JTAG
    pollUsb(_rxBuffer);
#endif
    rt = _rxBuffer.peek();

    tal_mutex_unlock(__mutex);

    return rt;
}

int SerialUART::read(void)
{
    if (!ownsPort())
        return -1;
    int rt = 0;

    tal_mutex_lock(__mutex);
#ifdef TUYA_SERIAL_USB_JTAG
    pollUsb(_rxBuffer);
#endif
    rt = _rxBuffer.read_char();

    tal_mutex_unlock(__mutex);

    return rt;
}

void SerialUART::flush(void)
{
#ifdef TUYA_SERIAL_USB_JTAG
    if (ownsPort())
        usb_serial_jtag_wait_tx_done(pdMS_TO_TICKS(100));
#endif
}

bool SerialUART::ownsPort() const
{
    return __uartID < TUYA_UART_NUM_MAX && __serialPtr[__uartID] == this;
}

size_t SerialUART::write(uint8_t c)
{
    return write(&c, 1);
}

size_t SerialUART::write(const uint8_t *c, size_t len)
{
    if (!ownsPort() || !c)
        return 0;
    size_t total = 0;
    while (total < len) {
#ifdef TUYA_SERIAL_USB_JTAG
        const size_t chunk = len - total > 64 ? 64 : len - total;
        int          sent  = usb_serial_jtag_write_bytes(c + total, chunk, pdMS_TO_TICKS(100));
#else
        const uint16_t chunk = len - total > UINT16_MAX ? UINT16_MAX : len - total;
        int sent = tkl_uart_write(static_cast<TUYA_UART_NUM_E>(__uartID), const_cast<uint8_t *>(c + total), chunk);
#endif
        if (sent <= 0 || static_cast<size_t>(sent) > chunk)
            break;
        total += sent;
        if (static_cast<size_t>(sent) != chunk)
            break;
    }
    return total;
}

SerialUART::operator bool()
{
    return (__uartID < TUYA_UART_NUM_MAX) ? true : false;
}

SerialUART _SerialUART0_(defaultSerial);
#ifdef TUYA_HAS_AUX_UART
SerialUART Serial1(1);
SerialUART Serial2(2);
#endif
