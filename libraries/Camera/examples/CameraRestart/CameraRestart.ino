/**
 * @file CameraRestart.ino
 * @brief Check camera shutdown by alternating capture formats on T5AI.
 * @copyright Copyright (c) 2026 Tuya Inc. All Rights Reserved.
 */

// T5AI DVP camera. Alternate formats to check that end() releases the previous session.
#include <Arduino.h>
#include "dvpCamera.h"

Camera camera;

void setup()
{
    Serial.begin(115200);
    if (board_register_hardware() != OPRT_OK) {
        Serial.println("Board registration failed");
        return;
    }

    for (int i = 0; i < 100; ++i) {
        CameraFormat format = (i % 2) ? CameraFormat::JPEG : CameraFormat::YUV422;
        OPERATE_RET  result = camera.begin(CameraResolution::RES_640X480, 15, format);
        if (result != OPRT_OK) {
            Serial.print("Camera open failed: ");
            Serial.println(result);
            return;
        }
        CameraFrame frame;
        result        = camera.getFrame(frame, format, 3000);
        bool received = result == OPRT_OK && frame.data && frame.dataLen;
        // The frame pointer is no longer valid after end().
        OPERATE_RET stopped = camera.end();
        if (!received || stopped != OPRT_OK || camera.isInitialized()) {
            Serial.print("Frame result: ");
            Serial.println(result);
            Serial.print("Stop result: ");
            Serial.println(stopped);
            return;
        }
        Serial.print("Completed cycle ");
        Serial.println(i + 1);
        delay(100);
    }
    Serial.println("Camera restart check passed");
}

void loop()
{
    delay(1000);
}
