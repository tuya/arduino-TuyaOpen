/**
 * @file TuyaBoardAudio.cpp
 * @brief Configure I2S recording and playback on the S3 Bread Compact.
 * @copyright Copyright (c) 2026 Tuya Inc. All Rights Reserved.
 */

// Match TuyaOpen's tdd_audio_no_codec PCM format without an always-on capture task.
#include "TuyaBoardAudio.h"
#include "pins_arduino.h"
#include "driver/i2s_std.h"

namespace TuyaBoardAudio
{
static i2s_chan_handle_t mic, speaker;
static constexpr size_t  frameSize = sampleRate / 100;

static bool openChannel(i2s_chan_handle_t &handle, bool capture)
{
    i2s_chan_config_t channel   = I2S_CHANNEL_DEFAULT_CONFIG(capture ? I2S_NUM_0 : I2S_NUM_1, I2S_ROLE_MASTER);
    channel.dma_frame_num       = frameSize;
    channel.dma_desc_num        = 4;
    channel.auto_clear_after_cb = !capture; // Output silence when the queue runs dry.
    if (i2s_new_channel(&channel, capture ? nullptr : &handle, capture ? &handle : nullptr) != ESP_OK)
        return false;

    i2s_std_config_t config   = {};
    config.clk_cfg            = I2S_STD_CLK_DEFAULT_CONFIG(sampleRate);
    config.slot_cfg           = I2S_STD_PHILIPS_SLOT_DEFAULT_CONFIG(I2S_DATA_BIT_WIDTH_32BIT, I2S_SLOT_MODE_MONO);
    config.slot_cfg.slot_mask = I2S_STD_SLOT_LEFT;
    config.gpio_cfg.mclk      = I2S_GPIO_UNUSED;
    config.gpio_cfg.bclk      = gpio_num_t(capture ? MIC_I2S_BCLK : SPK_I2S_BCLK);
    config.gpio_cfg.ws        = gpio_num_t(capture ? MIC_I2S_WS : SPK_I2S_WS);
    config.gpio_cfg.din       = capture ? gpio_num_t(MIC_I2S_DIN) : I2S_GPIO_UNUSED;
    config.gpio_cfg.dout      = capture ? I2S_GPIO_UNUSED : gpio_num_t(SPK_I2S_DOUT); // codespell:ignore dout
    if (i2s_channel_init_std_mode(handle, &config) == ESP_OK && i2s_channel_enable(handle) == ESP_OK)
        return true;
    i2s_del_channel(handle);
    handle = nullptr;
    return false;
}

static void closeChannel(i2s_chan_handle_t &handle)
{
    if (handle) {
        i2s_channel_disable(handle);
        i2s_del_channel(handle);
        handle = nullptr;
    }
}

void end()
{
    closeChannel(mic);
    closeChannel(speaker);
}

bool begin()
{
    if (mic && speaker)
        return true;
    if (openChannel(speaker, false) && openChannel(mic, true))
        return true;
    end();
    return false;
}

// Use at most 10 ms of scratch space. Return the number transferred on a timeout.
size_t read(int16_t *samples, size_t count)
{
    if (!mic || !samples)
        return 0;
    int32_t frame[frameSize];
    size_t  done = 0;
    while (done < count) {
        const size_t n      = count - done < frameSize ? count - done : frameSize;
        size_t       bytes  = 0;
        esp_err_t    status = i2s_channel_read(mic, frame, n * sizeof(int32_t), &bytes, 100);
        for (size_t i = 0; i < bytes / sizeof(int32_t); ++i) {
            int32_t value   = frame[i] >> 14;
            samples[done++] = value > INT16_MAX ? INT16_MAX : value < INT16_MIN ? INT16_MIN : int16_t(value);
        }
        if (status != ESP_OK || !bytes)
            break;
    }
    return done;
}

size_t write(const int16_t *samples, size_t count)
{
    if (!speaker || !samples)
        return 0;
    int32_t frame[frameSize];
    size_t  done = 0;
    while (done < count) {
        const size_t n = count - done < frameSize ? count - done : frameSize;
        for (size_t i = 0; i < n; ++i)
            frame[i] = int32_t(samples[done + i]) * 65536;
        size_t    bytes  = 0;
        esp_err_t status = i2s_channel_write(speaker, frame, n * sizeof(int32_t), &bytes, 100);
        done += bytes / sizeof(int32_t);
        if (status != ESP_OK || !bytes)
            break;
    }
    return done;
}
} // namespace TuyaBoardAudio
