/**
 * @file 07_Resources.ino
 * @brief TUYA_T5AI_BOARD with the 35565 LCD expansion and a speaker.
 * @copyright Copyright (c) 2026 Tuya Inc. All Rights Reserved.
 */
#include <TuyaAI.h>
#include <TuyaResources.h>

bool audioReady = false;

void setup()
{
    Serial.begin(115200);
    if (TuyaResources.begin())
        Serial.println("Restored preferences");
    if (board_register_hardware() != OPRT_OK) {
        Serial.println("Board registration failed");
    } else {
        audioReady = TuyaAI.Audio.begin() == OPRT_OK;
        if (TuyaAI.UI.begin() == OPRT_OK) {
            TuyaAI.UI.displayChatMode(AI_CHAT_MODE_HOLD);
            tuya_ui::status("STANDBY");
        } else {
            Serial.println("Display initialization failed");
        }
    }
    Serial.println("z Chinese / e English / s small / l large / p play / w save");
}

void loop()
{
    if (Serial.available()) {
        switch (Serial.read()) {
        case 'z':
            TuyaResources.setLanguage("zh-CN");
            break;
        case 'e':
            TuyaResources.setLanguage("en-US");
            break;
        case 's':
            TuyaResources.setTextFont("puhui_14_1");
            break;
        case 'l':
            TuyaResources.setTextFont("puhui_18_2");
            break;
        case 'p':
            if (!audioReady || TuyaAI.Audio.playAlert(AI_AUDIO_ALERT_POWER_ON) != OPRT_OK)
                Serial.println("Alert unavailable");
            break;
        case 'w':
            Serial.println(TuyaResources.save() ? "Saved" : "Save failed");
            break;
        default:
            return;
        }
        Serial.println(TuyaAI.getLanguageCode());
        Serial.println(TuyaResources.getTextFontName());
        Serial.println(TuyaResources.text("STANDBY"));
    }
    delay(20);
}
