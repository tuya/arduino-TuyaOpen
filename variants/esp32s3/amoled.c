/**
 * @file amoled.c
 * @brief Waveshare SH8601 QSPI display using the ESP-IDF panel IO driver.
 * @copyright Copyright (c) 2021-2026 Tuya Inc. All Rights Reserved.
 */
#ifdef ARDUINO_WAVESHARE_ESP32S3_AMOLED_18
#include <Arduino.h>
#include "driver/spi_master.h"
#include "esp_lcd_panel_io.h"
#include "esp_lcd_io_spi.h"

static esp_lcd_panel_io_handle_t io;

static bool command(uint8_t reg, const void *data, size_t length)
{
    return esp_lcd_panel_io_tx_param(io, 0x02000000 | (reg << 8), data, length) == ESP_OK;
}

static uint8_t line[LCD_WIDTH * 2];

static bool initPanel(void)
{
    spi_bus_config_t              bus = {.sclk_io_num     = LCD_SCK_PIN,
                                         .data0_io_num    = LCD_D0_PIN,
                                         .data1_io_num    = LCD_D1_PIN,
                                         .data2_io_num    = LCD_D2_PIN,
                                         .data3_io_num    = LCD_D3_PIN,
                                         .max_transfer_sz = sizeof(line),
                                         .flags           = SPICOMMON_BUSFLAG_QUAD};
    esp_lcd_panel_io_spi_config_t cfg = {.cs_gpio_num       = LCD_CS_PIN,
                                         .dc_gpio_num       = -1,
                                         .pclk_hz           = 40000000,
                                         .trans_queue_depth = 4,
                                         .lcd_cmd_bits      = 32,
                                         .lcd_param_bits    = 8,
                                         .flags.quad_mode   = 1};
    if (spi_bus_initialize(SPI2_HOST, &bus, SPI_DMA_CH_AUTO) != ESP_OK)
        return false;
    if (esp_lcd_new_panel_io_spi(SPI2_HOST, &cfg, &io) != ESP_OK) {
        spi_bus_free(SPI2_HOST);
        return false;
    }

    if (!command(0x11, NULL, 0))
        return false;
    delay(120);
    if (!command(0x3A, (uint8_t[]){0x55}, 1) || !command(0x53, (uint8_t[]){0x20}, 1))
        return false;
    delay(10);
    if (!command(0x2A, (uint8_t[]){0, 0, 1, 111}, 4))
        return false;
    if (!command(0x29, NULL, 0))
        return false;
    delay(10);
    return command(0x51, (uint8_t[]){0x60}, 1);
}

bool tuyaAmoledBegin(void)
{
    if (io || initPanel())
        return true;
    if (io) {
        esp_lcd_panel_io_del(io);
        io = NULL;
        spi_bus_free(SPI2_HOST);
    }
    return false;
}

bool tuyaAmoledDrawRow(uint16_t y, const uint16_t *pixels)
{
    if (!io || !pixels || y >= LCD_HEIGHT)
        return false;
    // Parameter transactions drain the previous color transfer before we reuse line.
    uint8_t row[] = {y >> 8, y & 0xff, y >> 8, y & 0xff};
    if (!command(0x2B, row, sizeof(row)))
        return false;
    for (int x = 0; x < LCD_WIDTH; x++) {
        line[2 * x]     = pixels[x] >> 8;
        line[2 * x + 1] = pixels[x] & 0xff;
    }
    return esp_lcd_panel_io_tx_color(io, 0x32002C00, line, sizeof(line)) == ESP_OK;
}
#endif
