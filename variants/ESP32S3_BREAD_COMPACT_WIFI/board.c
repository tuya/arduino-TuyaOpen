/**
 * @file board.c
 * @brief Register the Bread Compact peripherals for TuyaOpen AI applications.
 * @copyright Copyright (c) 2021-2026 Tuya Inc. All Rights Reserved.
 */
#include "board_com_api.h"
#include "pins_arduino.h"
#include "tal_api.h"
#include "tdd_audio_no_codec.h"
#include "tdd_button_gpio.h"
#include "tdd_led_esp_ws1280.h"
#include "tdd_disp_esp_ssd1306.h"

OPERATE_RET board_register_hardware(void)
{
    OPERATE_RET          rt  = OPRT_OK;
    TDD_LED_WS1280_CFG_T led = {
        .gpio      = RGB_BUILTIN,
        .led_count = 1,
        .color     = 0x001F00,
    };
    BUTTON_GPIO_CFG_T button = {
        .pin                = BUTTON_BUILTIN,
        .level              = TUYA_GPIO_LEVEL_LOW,
        .mode               = BUTTON_TIMER_SCAN_MODE,
        .pin_type.gpio_pull = TUYA_GPIO_PULLUP,
    };
    TDD_AUDIO_NO_CODEC_T audio = {
        .i2s_id          = 0,
        .mic_sample_rate = 16000,
        .spk_sample_rate = 16000,
    };
    TDD_DISP_ESP_LCD_CFG_T display = {
        .width     = OLED_WIDTH,
        .height    = OLED_HEIGHT,
        .pixel_fmt = TUYA_PIXEL_FMT_MONOCHROME,
        .rotation  = TUYA_DISPLAY_ROTATION_0,
        .is_swap   = false,
        .bl.type   = TUYA_DISP_BL_TP_NONE,
    };
    OLED_SSD1306_HW_CFG_T oled = {
        .i2c_port     = OLED_I2C_PORT,
        .sda_io       = SDA,
        .scl_io       = SCL,
        .dev_addr     = OLED_I2C_ADDR,
        .panel_height = OLED_HEIGHT,
    };

    TUYA_CALL_ERR_RETURN(tdd_led_esp_ws1280_register(LED_NAME, &led));
    TUYA_CALL_ERR_RETURN(tdd_gpio_button_register(BUTTON_NAME, &button));
    TUYA_CALL_ERR_RETURN(tdd_audio_no_codec_register(AUDIO_CODEC_NAME, audio));
    return tdd_disp_esp_ssd1306_register(DISPLAY_NAME, &oled, &display);
}
