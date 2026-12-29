/**
 * @file ln_types.h
 * @brief Integer types required by the LN882H runtime header.
 * @copyright Copyright (c) 2021-2026 Tuya Inc. All Rights Reserved.
 */
#pragma once
// vendor-ln882h 0.0.2 omits ln_types.h. Its FreeRTOS runtime.h only needs
// uint16_t and uint32_t for the tick compensation declarations.
#include <stdint.h>
