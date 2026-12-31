/**
 * @file core_io.cpp
 * @brief Test PWM scaling and interrupt dispatch.
 * @copyright Copyright (c) 2021-2026 Tuya Inc. All Rights Reserved.
 */
#include <cassert>
#include <cstdint>
#include <cstddef>
using pin_size_t          = uint8_t;
using OPERATE_RET         = int;
using TUYA_ADC_NUM_E      = int;
using TUYA_PWM_NUM_E      = int;
using TUYA_GPIO_NUM_E     = int;
using TUYA_ADC_BASE_CFG_T = int;
struct TUYA_PWM_BASE_CFG_T {
    int duty;
};
using voidFuncPtr      = void (*)();
using voidFuncPtrParam = void (*)(void *);
using TUYA_GPIO_IRQ_CB = voidFuncPtrParam;
struct TUYA_GPIO_IRQ_T {
    int              mode;
    TUYA_GPIO_IRQ_CB cb;
    void            *arg;
};
enum PinStatus { LOW, HIGH, CHANGE, FALLING, RISING };
enum {
    OPRT_OK,
    TUYA_GPIO_IRQ_FALL,
    TUYA_GPIO_IRQ_RISE,
    TUYA_GPIO_IRQ_RISE_FALL,
    TUYA_PWM_NUM_MAX,
    TUYA_GPIO_NUM_MAX      = 32,
    TUYA_ADC_INVALID_VALUE = 255
};
int adcPinToChannel(int)
{
    return 0;
}
int adcPinToNum(int)
{
    return 0;
}
int adcCfgGet(int)
{
    return 0;
}
int tkl_adc_init(int, int *)
{
    return 0;
}
int tkl_adc_read_single_channel(int, int, int32_t *)
{
    return 0;
}
void tkl_adc_deinit(int) {}
int  pwmPinToNum(int)
{
    return 0;
}
TUYA_PWM_BASE_CFG_T pwmCfgGet(int)
{
    return {};
}
int duty;
int tkl_pwm_init(int, TUYA_PWM_BASE_CFG_T *cfg)
{
    duty = cfg->duty;
    return 0;
}
void            tkl_pwm_start(int) {}
TUYA_GPIO_IRQ_T irq;
int             enabled, fired, error;
int             tkl_gpio_irq_init(int, TUYA_GPIO_IRQ_T *cfg)
{
    if (!error)
        irq = *cfg;
    return error;
}
int tkl_gpio_irq_enable(int)
{
    ++enabled;
    return 0;
}
int tkl_gpio_irq_disable(int)
{
    --enabled;
    return 0;
}
#include "wiring_analog.cpp"
#include "Interrupts.cpp"

int main()
{
    analogWrite(1, -2);
    assert(duty == 0);
    analogWrite(1, 128);
    assert(duty == 5020);
    analogWrite(1, 255);
    assert(duty == 10000);
    analogWrite(1, 500);
    assert(duty == 10000);
    attachInterrupt(
        2, [] { ++fired; }, CHANGE);
    assert(enabled == 1 && irq.mode == TUYA_GPIO_IRQ_RISE_FALL);
    irq.cb(irq.arg);
    assert(fired == 1);
    // Invalid modes and failed registration must leave the previous handler intact.
    attachInterrupt(
        2, [] {}, LOW);
    irq.cb(irq.arg);
    assert(fired == 2);
    error = -1;
    attachInterrupt(
        2, [] {}, RISING);
    irq.cb(irq.arg);
    assert(fired == 3 && enabled == 1);
    detachInterrupt(2);
    error = -1;
    attachInterrupt(
        2, [] {}, RISING);
    assert(enabled == 0);
}
