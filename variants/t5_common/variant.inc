#include "hw_port.inc"
#include "tal_api.h"
#include "board_com_api.h"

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

OPERATE_RET board_register_hardware(void)
{
    return OPRT_OK;
}

volatile const char build_version[]                    = __DATE__ " " __TIME__;
void               *__dso_handle __attribute__((weak)) = 0;
