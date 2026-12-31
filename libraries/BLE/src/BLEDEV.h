/**
 * @file BLEDEV.h
 * @brief Arduino BLE device and advertising interface.
 * @copyright Copyright (c) 2021-2026 Tuya Inc. All Rights Reserved.
 */
#ifndef _BLEDEV_H_
#define _BLEDEV_H_

#if defined(ARDUINO_CHIP_esp32c2) && !defined(ENABLE_BLUETOOTH)
#error "TuyaOpen ESP32-C2 uses the Wi-Fi-only SDK. Select a Bluetooth-enabled board for BLE."
#endif

#include "BLEAdvertising.h"
#include "BLEServer.h"

class BLEDEV
{
public:
    static int ble_common_connect_handle;

    static BLEServer      *createServer();
    static BLEAdvertising *getAdvertising();
    static void            init();

private:
    static BLEServer      *g_pServer;
    static BLEAdvertising *g_bleAdvertising;
};

#endif
