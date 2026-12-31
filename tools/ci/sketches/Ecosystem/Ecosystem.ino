/**
 * @file Ecosystem.ino
 * @brief Combined Library Manager integration test.
 * @copyright Copyright (c) 2021-2026 Tuya Inc. All Rights Reserved.
 */
// Link the actual Library Manager dependencies together without network credentials.
#include <Arduino.h>
#include <SPI.h>
#include <Wire.h>
#include <WiFi.h>
#include <ArduinoJson.h>
#include <PubSubClient.h>
#include <ArduinoHttpClient.h>
#include <Bounce2.h>
#include <OneButton.h>
#include <TinyGPS++.h>
#include <NTPClient.h>
#include <Adafruit_Sensor.h>
#include <CRC32.h>
#include <StreamUtils.h>
#include <Adafruit_SPIDevice.h>
#include <RTClib.h>

#if !defined(ARDUINO_ARCH_TUYA_OPEN) || !defined(TUYA_HAS_IOT)
#error Missing Arduino architecture or IoT capability
#endif

WiFiClient         tcp;
WiFiUDP            udp;
PubSubClient       mqtt(tcp);
HttpClient         http(tcp, "localhost", 80);
NTPClient          ntp(udp);
TinyGPSPlus        gps;
Bounce             button;
OneButton          click;
RTC_DS3231         rtc;
Adafruit_SPIDevice spiDevice(SS);

void setup()
{
    Serial.begin(115200);
    JsonDocument doc;
    doc["pins"]   = MOSI + MISO + SCK + SS;
    doc["rtc"]    = rtc.begin();
    doc["spi"]    = spiDevice.begin();
    doc["irq"]    = digitalPinToInterrupt(1);
    doc["crc"]    = CRC32::calculate("123456789", 9);
    doc["sensor"] = sizeof(sensors_event_t);
    doc["http"]   = http.connected();
    doc["mqtt"]   = mqtt.connected();
    doc["time"]   = ntp.getEpochTime();
    doc["gps"]    = gps.charsProcessed();
    button.interval(20);
    click.tick(false);
    StringPrint output;
    serializeJson(doc, output);
    Serial.println(output.str());
}

void loop() {}
