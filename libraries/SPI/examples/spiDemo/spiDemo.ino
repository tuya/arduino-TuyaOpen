/**
 * @file spiDemo.ino
 * @brief Send a fresh full-duplex SPI buffer on each iteration.
 * @copyright Copyright (c) 2021-2026 Tuya Inc. All Rights Reserved.
 */
// SPI Pin      T2
//   SCK -----> 14
//  MOSI -----> 16
//  MISO -----> 17
//   CS  -----> 15

#include "SPI.h"

void setup()
{
#ifdef ARDUINO_CHIP_esp32
    if (SS != 0xff) {
        SPI.begin(SS); // Keep CS asserted from beginTransaction to endTransaction.
        return;
    }
#endif
    SPI.begin();
}

void loop()
{
    // T2 clock setting suggest 1M ~ 8M
    // T2 only support MSBFIRST
    SPI.beginTransaction(SPISettings(8000000, MSBFIRST, SPI_MODE0));
    char str[] = "Hello Arduino."; // transfer replaces the buffer with RX bytes
    SPI.transfer(str, sizeof(str));
    SPI.endTransaction();

    delay(3 * 1000);
}
