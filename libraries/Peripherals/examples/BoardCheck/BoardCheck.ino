/**
 * @file BoardCheck.ino
 * @brief Board bring-up test. No network, credentials or flash writes required.
 * @copyright Copyright (c) 2021-2026 Tuya Inc. All Rights Reserved.
 */

#include <Arduino.h>
#if defined(OLED_I2C_ADDR) || defined(ARDUINO_WAVESHARE_ESP32S3_AMOLED_18)
#include <Wire.h>
#include <TuyaBoardDisplay.h>

static bool panelReady;

static bool showPattern()
{
#ifdef OLED_I2C_ADDR
    uint8_t pixels[OLED_WIDTH];
    for (int page = 0; page < OLED_HEIGHT / 8; ++page) {
        for (int x = 0; x < OLED_WIDTH; ++x)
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

#ifdef ARDUINO_ESP32S3_BREAD_COMPACT_WIFI
#include <TuyaBoardAudio.h>

// Only capture while running this local test. No network or storage is used.
static void testAudio()
{
    static int16_t pcm[TuyaBoardAudio::sampleRate / 2];
    if (!TuyaBoardAudio::begin()) {
        Serial.println("I2S setup failed.");
        return;
    }
    const size_t count = sizeof(pcm) / sizeof(pcm[0]);
    size_t       n     = TuyaBoardAudio::read(pcm, count);
    int          peak  = 0;
    for (size_t i = 0; i < n; ++i) {
        int level = abs(int(pcm[i]));
        if (level > peak)
            peak = level;
        pcm[i] /= 8;
    }
    Serial.print("Mic peak: ");
    Serial.println(peak);
    size_t sent = TuyaBoardAudio::write(pcm, n);
    delay(60); // Drain four 10 ms DMA buffers.
    TuyaBoardAudio::end();
    Serial.println(n == count && sent == count ? "I2S transferred. Check playback." : "I2S transfer failed.");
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
#if defined(OLED_I2C_ADDR) || defined(ARDUINO_WAVESHARE_ESP32S3_AMOLED_18)
    panelReady = TuyaBoardDisplay::begin() && showPattern();
    Serial.println(panelReady ? "Pattern sent. Check the display." : "Display setup failed.");
#endif
#ifdef ARDUINO_ESP32S3_BREAD_COMPACT_WIFI
    const int16_t silence[160] = {};
    bool          ready        = TuyaBoardAudio::begin() && TuyaBoardAudio::write(silence, 160) == 160;
    Serial.println(ready ? "I2S ready. Press BOOT to record and play 0.5 s." : "I2S setup failed.");
    TuyaBoardAudio::end();
#endif
    if (BUTTON_BUILTIN != 0xFF)
        pinMode(BUTTON_BUILTIN, INPUT_PULLUP);
    if (LED_BUILTIN != 0xFF)
        pinMode(LED_BUILTIN, OUTPUT);
#ifdef ARDUINO_ESP32S3_BREAD_COMPACT_WIFI
    Serial.println(boardRgbWrite(0, 0, 0) ? "RGB ready." : "RGB transfer failed.");
#endif
}

void loop()
{
#ifdef ARDUINO_ESP32S3_BREAD_COMPACT_WIFI
    static bool wasPressed;
    bool        pressed = digitalRead(BUTTON_BUILTIN) == LOW;
    if (pressed && !wasPressed) {
        Serial.println("BOOT pressed. Recording...");
        testAudio();
    }
    wasPressed = pressed;
#endif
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
