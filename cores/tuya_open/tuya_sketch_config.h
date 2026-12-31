/**
 * @file tuya_sketch_config.h
 * @brief Keep application identity out of legacy SDK defaults.
 * @copyright Copyright (c) 2021-2026 Tuya Inc. All Rights Reserved.
 */
#pragma once

// The previously released T5 SDK carries the chat demo's PID and name.
// Load it once and discard those defaults without touching sketch overrides.
#ifndef TUYA_PRODUCT_ID
#include "tuya_kconfig.h"
#undef TUYA_PRODUCT_ID
#else
#include "tuya_kconfig.h"
#endif
#undef PROJECT_NAME
#define PROJECT_NAME BOARD_NAME

#if defined(TUYA_DISPLAY_COUNT) && TUYA_DISPLAY_COUNT == 2
#define TUYA_SECOND_DISPLAY_NAME "display2"
#endif
