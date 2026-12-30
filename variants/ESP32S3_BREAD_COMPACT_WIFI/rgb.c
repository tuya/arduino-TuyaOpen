/**
 * @file rgb.c
 * @brief Drive the onboard WS2812 LED on the S3 Bread Compact.
 * @copyright Copyright (c) 2026 Tuya Inc. All Rights Reserved.
 */

// Single WS2812, GRB order. Release the RMT channel after each update.
#include "pins_arduino.h"
#include "driver/rmt_tx.h"

bool boardRgbWrite(uint8_t red, uint8_t green, uint8_t blue)
{
    const rmt_tx_channel_config_t config = {
        .gpio_num          = RGB_BUILTIN,
        .clk_src           = RMT_CLK_SRC_DEFAULT,
        .resolution_hz     = 10000000,
        .mem_block_symbols = 48,
        .trans_queue_depth = 1,
    };
    rmt_channel_handle_t channel = NULL;
    if (rmt_new_tx_channel(&config, &channel) != ESP_OK)
        return false;

    // 100 ns ticks, matching TuyaOpen's tdd_led_esp_ws1280 driver.
    uint32_t          color    = ((uint32_t)green << 16) | ((uint32_t)red << 8) | blue;
    rmt_symbol_word_t data[25] = {0};
    for (unsigned i = 0; i < 24; i++) {
        bool one          = color & (1u << (23 - i));
        data[i].level0    = 1;
        data[i].duration0 = one ? 8 : 4;
        data[i].duration1 = one ? 5 : 9;
    }
    data[24].duration0 = data[24].duration1 = 1500; // 300 us low to latch

    rmt_encoder_handle_t            encoder = NULL;
    const rmt_copy_encoder_config_t copy    = {};
    const rmt_transmit_config_t     tx      = {0};
    bool                            ok      = false;
    if (rmt_new_copy_encoder(&copy, &encoder) == ESP_OK) {
        if (rmt_enable(channel) == ESP_OK) {
            ok = rmt_transmit(channel, encoder, data, sizeof(data), &tx) == ESP_OK &&
                 rmt_tx_wait_all_done(channel, -1) == ESP_OK;
            rmt_disable(channel);
        }
        rmt_del_encoder(encoder);
    }
    rmt_del_channel(channel);
    return ok;
}
