/**
 * @file bus.cpp
 * @brief Test I2C and UART lifetimes using host drivers.
 * @copyright Copyright (c) 2021-2026 Tuya Inc. All Rights Reserved.
 */
#include <cassert>
#include <cstdlib>
#include <cstring>
#include <string>
#include "api/HardwareI2C.h"
#include "api/HardwareSerial.h"
using namespace arduino;
size_t arduino::Print::write(const uint8_t *, size_t n)
{
    return n;
}
struct Log {
    template <typename T> void println(T) {}
} Serial;
#define String std::to_string
using pin_size_t     = uint8_t;
using TUYA_I2C_NUM_E = int;
struct TUYA_IIC_BASE_CFG_T {
    int role, addr_width, speed;
};
enum {
    OPRT_OK,
    TUYA_I2C_NUM_MAX = 2,
    SDA,
    SCL,
    TUYA_IIC0_SCL,
    TUYA_IIC0_SDA,
    TUYA_IIC1_SCL,
    TUYA_IIC1_SDA,
    TUYA_IIC_MODE_MASTER,
    TUYA_IIC_ADDRESS_7BIT,
    TUYA_IIC_BUS_SPEED_400K,
    TUYA_IIC_BUS_SPEED_1M,
    TUYA_IIC_BUS_SPEED_3_4M,
    TUYA_IIC_BUS_SPEED_100K
};
int   speed, sends, failAlloc;
void *tal_malloc(size_t n)
{
    return failAlloc ? nullptr : malloc(n);
}
void tal_free(void *p)
{
    free(p);
}
int tkl_io_pinmux_config(int, int)
{
    return 0;
}
int wirePort = -1;
int tkl_i2c_init(int port, TUYA_IIC_BASE_CFG_T *cfg)
{
    wirePort = port;
    speed    = cfg->speed;
    return 0;
}
int tkl_i2c_deinit(int)
{
    speed = 0;
    return 0;
}
int tkl_i2c_master_send(int, int, void *, int, bool)
{
    ++sends;
    return 0;
}
int tkl_i2c_master_receive(int, int, void *, int, bool)
{
    return 0;
}
#include "Wire.cpp"
#undef String

using MUTEX_HANDLE    = void *;
using TUYA_UART_NUM_E = int;
struct TUYA_UART_BASE_CFG_T {
    int baudrate, databits, stopbits, parity, flowctrl;
};
enum {
    defaultSerial,
    TUYA_UART_NUM_MAX = 3,
    TUYA_UART_DATA_LEN_5BIT,
    TUYA_UART_DATA_LEN_6BIT,
    TUYA_UART_DATA_LEN_7BIT,
    TUYA_UART_DATA_LEN_8BIT,
    TUYA_UART_STOP_LEN_1BIT,
    TUYA_UART_STOP_LEN_1_5BIT1,
    TUYA_UART_STOP_LEN_2BIT,
    TUYA_UART_PARITY_TYPE_NONE,
    TUYA_UART_PARITY_TYPE_EVEN,
    TUYA_UART_PARITY_TYPE_ODD,
    TUYA_UART_FLOWCTRL_NONE
};
int ports, locks, initError, starts;
int tal_mutex_create_init(void **)
{
    ++locks;
    return 0;
}
void tal_mutex_release(void **)
{
    --locks;
}
void tal_mutex_lock(void *)
{
    assert(locks);
}
void tal_mutex_unlock(void *) {}
int  tkl_uart_init(int, TUYA_UART_BASE_CFG_T *)
{
    if (initError)
        return -1;
    ++starts;
    ++ports;
    return 0;
}
void tkl_uart_deinit(int)
{
    --ports;
}
int tkl_uart_write(int, void *, uint16_t)
{
    return -1;
}
int tkl_uart_read(int, void *, int)
{
    return 0;
}
void tkl_uart_rx_irq_cb_reg(int, void (*)(int)) {}
#ifdef TUYA_CONSOLE_usb
using usb_serial_jtag_driver_config_t = int;
#define USB_SERIAL_JTAG_DRIVER_CONFIG_DEFAULT() 0
#define pdMS_TO_TICKS(ms)                       (ms)
static const int   ESP_OK = 0;
static int         installs, flushes, vfs;
static bool        installed;
static std::string rx, tx;
bool               usb_serial_jtag_is_driver_installed()
{
    return installed;
}
int usb_serial_jtag_driver_install(int *)
{
    assert(!installed);
    ++installs;
    installed = !initError;
    return initError;
}
void usb_serial_jtag_vfs_use_driver()
{
    ++vfs;
}
int usb_serial_jtag_read_bytes(void *data, size_t size, int timeout)
{
    assert(installed && !timeout);
    size = std::min(size, rx.size());
    memcpy(data, rx.data(), size);
    rx.erase(0, size);
    return size;
}
int usb_serial_jtag_write_bytes(const void *data, size_t size, int timeout)
{
    assert(installed && size <= 64 && timeout > 0);
    tx.append(static_cast<const char *>(data), size);
    return size;
}
void usb_serial_jtag_wait_tx_done(int timeout)
{
    assert(timeout > 0);
    ++flushes;
}
#endif
#include "SerialUART.cpp"

int main()
{
#if defined(TUYA_CONSOLE_usb)
    SerialUART usb(defaultSerial), invalidUsb(1);
    invalidUsb.begin(9600);
    assert(!ports && !locks);
    initError = 1;
    usb.begin(115200);
    assert(!locks && !installed && !usb.available());
    initError = 0;
    usb.begin(115200);
    usb.begin(9600);
    assert(installs == 2 && vfs == 1 && !ports && locks == 1);
    rx = std::string(300, 'Z');
    assert(usb.available() == 256 && usb.peek() == 'Z');
    for (int i = 0; i < 300; ++i)
        assert(usb.read() == 'Z');
    assert(usb.read() == -1);
    std::string payload(200, 'X');
    assert(usb.write(payload.c_str()) == 200 && tx == payload);
    usb.flush();
    assert(flushes == 1);
    usb.end();
    usb.end();
    assert(!ports && !locks && !usb.write(uint8_t(0)));
    usb.begin(115200);
    assert(installs == 2 && !starts && locks == 1);
    usb.end();
    assert(!ports && !locks);
#else
    Serial1.begin(115200);
    Serial2.begin(115200);
    assert(ports == 2);
    Serial1.end();
    Serial2.end();
    Wire.begin();
    assert(wirePort == TUYA_DEFAULT_WIRE_PORT);
    Wire.setClock(400000);
    assert(speed == TUYA_IIC_BUS_SPEED_400K);
    Wire.beginTransmission(42);
    uint8_t data[129] = {};
    assert(Wire.write(data, sizeof(data)) == 128);
    assert(Wire.endTransmission() == 1 && sends == 0);
    Wire.beginTransmission(42);
    assert(Wire.endTransmission() == 0 && sends == 1);
    failAlloc = 1;
    assert(Wire.setBufferSize(512) == 0);
    assert(Wire.write(uint8_t(0)) == 1);
    Wire.end();
    SerialUART a(1), b(1), invalid(255);
    assert(a.read() == -1 && !a.available());
    invalid.end();
    a.begin(9600);
    a.begin(115200);
    b.begin(115200);
    b.end();
    assert(ports == 1 && locks == 1);
    assert(a.write(uint8_t(1)) == 0);
    a.end();
    a.end();
    initError = 1;
    a.begin(115200);
    assert(!ports && !locks);
#endif
}
