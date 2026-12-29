/**
 * @file BoardCheck.ino
 * @brief Board bring-up test. No network, credentials or flash writes required.
 * @copyright Copyright (c) 2021-2026 Tuya Inc. All Rights Reserved.
 */

#include <Arduino.h>
#if defined(ARDUINO_XINGZHI_ESP32S3_CUBE_096) || defined(ARDUINO_WAVESHARE_ESP32S3_AMOLED_18)
#include <Wire.h>
#include <TuyaBoardDisplay.h>

static bool panelReady;

static bool showPattern()
{
#ifdef ARDUINO_XINGZHI_ESP32S3_CUBE_096
    uint8_t pixels[128];
    for (int page = 0; page < 8; ++page) {
        for (int x = 0; x < 128; ++x)
            pixels[x] = (page + x / 8) % 2 ? 0 : 0xff;
        if (!TuyaBoardDisplay::drawPage(page, pixels))
            return false;
    }
#else
    const uint16_t bars[] = {0xF800, 0x07E0, 0x001F, 0xFFFF};
    uint16_t       pixels[LCD_WIDTH];
    for (int x = 0; x < LCD_WIDTH; ++x)
        pixels[x] = bars[4 * x / LCD_WIDTH];
    for (int y = 0; y < LCD_HEIGHT; ++y)
        if (!TuyaBoardDisplay::drawRow(y, pixels))
            return false;
#endif
    return true;
}
#endif

void setup()
{
    Serial.begin(115200);
    delay(500);
    Serial.println(BOARD_NAME);
#ifdef TUYA_OTA_SLOT_BYTES
    Serial.print("Flash layout (MB): ");
    Serial.println(TUYA_FLASH_MB);
    Serial.print("OTA slot limit (bytes): ");
    Serial.println(TUYA_OTA_SLOT_BYTES);
#endif
#if defined(ARDUINO_XINGZHI_ESP32S3_CUBE_096) || defined(ARDUINO_WAVESHARE_ESP32S3_AMOLED_18)
    panelReady = TuyaBoardDisplay::begin() && showPattern();
    Serial.println(panelReady ? "Pattern sent. Check the display." : "Display setup failed.");
#endif
    if (BUTTON_BUILTIN != 0xFF)
        pinMode(BUTTON_BUILTIN, INPUT_PULLUP);
    if (LED_BUILTIN != 0xFF)
        pinMode(LED_BUILTIN, OUTPUT);
}

void loop()
{
    static unsigned long last;
    if (millis() - last >= 500) {
        last = millis();
        if (LED_BUILTIN != 0xFF)
            digitalWrite(LED_BUILTIN, (last / 500) % 2 ? HIGH : LOW);
        Serial.print("Running ");
        Serial.print(BOARD_NAME);
        if (BUTTON_BUILTIN != 0xFF && digitalRead(BUTTON_BUILTIN) == LOW)
            Serial.print(" button down");
        Serial.println();
    }
#ifdef ARDUINO_WAVESHARE_ESP32S3_AMOLED_18
    uint16_t x, y;
    if (panelReady && TuyaBoardDisplay::readTouch(x, y)) {
        Serial.print("Touch x=");
        Serial.print(x);
        Serial.print(" y=");
        Serial.println(y);
    }
#endif
    delay(50);
}
