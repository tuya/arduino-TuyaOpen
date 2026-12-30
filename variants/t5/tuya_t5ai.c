/**
 * @file tuya_t5ai.c
 * @brief tuya_t5ai module is used to
 * @version 0.1
 * @copyright Copyright (c) 2021-2026 Tuya Inc. All Rights Reserved.
 */

#include "tuya_cloud_types.h"

#include "tal_api.h"
#include "pins_arduino.h"

#ifdef TUYA_POWER_HOLD_PIN
#include "tkl_gpio.h"

// Drive the battery latch high from the first output cycle. pinMode(OUTPUT)
// starts low and could cut power before the sketch has a chance to run.
void initVariant(void)
{
    TUYA_GPIO_BASE_CFG_T cfg = {
        .direct = TUYA_GPIO_OUTPUT,
        .mode   = TUYA_GPIO_PUSH_PULL,
        .level  = TUYA_GPIO_LEVEL_HIGH,
    };
    OPERATE_RET rt = tkl_gpio_init(TUYA_POWER_HOLD_PIN, &cfg);
    if (rt != OPRT_OK) {
        PR_ERR("Power hold GPIO init failed (%d)", rt);
    }
}
#endif

/***********************************************************
************************macro define************************
***********************************************************/

/***********************************************************
***********************typedef define***********************
***********************************************************/

/***********************************************************
********************function declaration********************
***********************************************************/

/***********************************************************
***********************variable define**********************
***********************************************************/

/***********************************************************
***********************function define**********************
***********************************************************/
/**
 * @brief Registers all the hardware peripherals (audio, button, LED) on the board.
 *
 * @return Returns OPERATE_RET_OK on success, or an appropriate error code on failure.
 */
OPERATE_RET board_register_hardware(void)
{
    OPERATE_RET rt = OPRT_OK;

    return rt;
}
