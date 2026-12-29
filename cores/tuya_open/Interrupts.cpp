/**
 * @file Interrupts.cpp
 * @brief GPIO interrupt registration and dispatch.
 * @copyright Copyright (c) 2021-2026 Tuya Inc. All Rights Reserved.
 */
#include "Arduino.h"
#include "tkl_gpio.h"

namespace
{
voidFuncPtr callbacks[TUYA_GPIO_NUM_MAX] = {};

void dispatch(void *arg)
{
    auto callback = *static_cast<voidFuncPtr *>(arg);
    if (callback)
        callback();
}

void configureInterrupt(pin_size_t pin, voidFuncPtrParam callback, PinStatus mode, void *param, voidFuncPtr simple)
{
    if (pin >= TUYA_GPIO_NUM_MAX || !callback)
        return;
    TUYA_GPIO_IRQ_T config = {};
    config.cb              = callback;
    config.arg             = param;
    switch (mode) {
    case FALLING:
        config.mode = TUYA_GPIO_IRQ_FALL;
        break;
    case RISING:
        config.mode = TUYA_GPIO_IRQ_RISE;
        break;
    case CHANGE:
        config.mode = TUYA_GPIO_IRQ_RISE_FALL;
        break;
    default:
        return;
    }
    auto gpio = static_cast<TUYA_GPIO_NUM_E>(pin);
    if (tkl_gpio_irq_init(gpio, &config) != OPRT_OK)
        return;
    callbacks[pin] = simple;
    tkl_gpio_irq_enable(gpio);
}
} // namespace

void attachInterruptParam(pin_size_t pin, voidFuncPtrParam callback, PinStatus mode, void *param)
{
    configureInterrupt(pin, callback, mode, param, nullptr);
}

void attachInterrupt(pin_size_t pin, voidFuncPtr callback, PinStatus mode)
{
    if (pin >= TUYA_GPIO_NUM_MAX || !callback)
        return;
    configureInterrupt(pin, dispatch, mode, &callbacks[pin], callback);
}

void detachInterrupt(pin_size_t pin)
{
    if (pin >= TUYA_GPIO_NUM_MAX)
        return;
    tkl_gpio_irq_disable(static_cast<TUYA_GPIO_NUM_E>(pin));
    callbacks[pin] = nullptr;
}
