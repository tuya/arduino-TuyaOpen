/**
 * @file T5AI_Expansion.ino
 * @brief Offline display and camera check for TUYA_T5AI_BOARD. Select modules in appConfig.json.
 * @copyright Copyright (c) 2026 Tuya Inc. All Rights Reserved.
 */
#include <Arduino.h>
#include <board_com_api.h>

#if TUYA_DISPLAY_COUNT > 0
#include <Display.h>
Display panels[TUYA_DISPLAY_COUNT];
#endif
#if TUYA_HAS_CAMERA
#include <dvpCamera.h>
Camera camera;
#endif

void setup()
{
    Serial.begin(115200);
    if (board_register_hardware() != OPRT_OK) {
        Serial.println("Board registration failed");
        return;
    }
    Serial.println("T5AI expansion check");
#if TUYA_DISPLAY_COUNT > 0
    for (uint8_t i = 0; i < TUYA_DISPLAY_COUNT; ++i) {
        Serial.print("Panel ");
        Serial.print(i);
        if (panels[i].begin(i) != OPRT_OK) {
            Serial.println(" unavailable");
            continue;
        }
        Serial.print(" ");
        Serial.print(panels[i].getWidth());
        Serial.print(" x ");
        Serial.println(panels[i].getHeight());
    }
#if TUYA_HAS_TOUCH
    if (panels[0].beginTouch() != OPRT_OK)
        Serial.println("Touch unavailable");
#endif
#endif
#if TUYA_HAS_CAMERA
    if (camera.begin(CameraResolution::RES_640X480, 15, CameraFormat::JPEG) != OPRT_OK)
        Serial.println("Camera unavailable");
#endif
}

void loop()
{
#if TUYA_HAS_TOUCH
    uint16_t x, y;
    if (panels[0].readTouch(x, y)) {
        Serial.print("Touch ");
        Serial.print(x);
        Serial.print(", ");
        Serial.println(y);
    }
#endif
    delay(40);
    static uint32_t last = 0;
    if (millis() - last < 1000)
        return;
    last = millis();
#if TUYA_DISPLAY_COUNT > 0
    static bool light = false;
    light             = !light;
    for (uint8_t i = 0; i < TUYA_DISPLAY_COUNT; ++i) {
        if (panels[i].isInitialized() && panels[i].fillScreen(light != (i == 1) ? 0xFFFFFF : 0) != OPRT_OK)
            Serial.println("Panel fill failed");
    }
#endif
#if TUYA_HAS_CAMERA
    if (camera.isInitialized()) {
        CameraFrame frame;
        if (camera.getFrame(frame, CameraFormat::JPEG, 0) == OPRT_OK) {
            Serial.print("JPEG bytes: ");
            Serial.println(frame.dataLen);
        } else {
            Serial.println("Frame timeout or capture error");
        }
    }
#endif
}
