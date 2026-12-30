/**
 * @file TuyaBoardAudio.h
 * @brief Audio interface for the S3 Bread Compact.
 * @copyright Copyright (c) 2026 Tuya Inc. All Rights Reserved.
 */

#pragma once
#include <stddef.h>
#include <stdint.h>

// ESP32S3_BREAD_COMPACT_WIFI. Single caller, signed mono PCM, counts in samples.
namespace TuyaBoardAudio
{
constexpr unsigned sampleRate = 16000;
bool               begin();
size_t             read(int16_t *samples, size_t count);
size_t             write(const int16_t *samples, size_t count);
void               end();
} // namespace TuyaBoardAudio
