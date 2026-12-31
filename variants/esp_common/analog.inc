uint8_t adcPinToChannel(uint8_t pin)
{
    for (uint8_t i = 0; i < sizeof(adcPins); ++i) {
        if (adcPins[i] == pin) {
            return i;
        }
    }
    return TUYA_ADC_INVALID_VALUE;
}

TUYA_ADC_NUM_E adcPinToNum(uint8_t pin)
{
    return TUYA_ADC_NUM_0;
}

TUYA_ADC_BASE_CFG_T adcCfgGet(uint8_t pin)
{
    TUYA_ADC_BASE_CFG_T cfg = {
        .ch_nums  = 1,
        .width    = 12,
        .mode     = TUYA_ADC_CONTINUOUS,
        .type     = TUYA_ADC_INNER_SAMPLE_VOL,
        .conv_cnt = 1,
    };
    uint8_t channel = adcPinToChannel(pin);
    if (channel != TUYA_ADC_INVALID_VALUE) {
        cfg.ch_list.data = 1u << channel;
    }
    return cfg;
}

TUYA_PWM_NUM_E pwmPinToNum(uint8_t pin)
{
    for (uint8_t i = 0; i < sizeof(pwmPins); ++i) {
        if (pwmPins[i] == pin) {
            return (TUYA_PWM_NUM_E)i;
        }
    }
    return TUYA_PWM_NUM_MAX;
}

TUYA_PWM_BASE_CFG_T pwmCfgGet(uint8_t pin)
{
    return (TUYA_PWM_BASE_CFG_T){
        .polarity   = TUYA_PWM_NEGATIVE,
        .count_mode = TUYA_PWM_CNT_UP,
        .duty       = 5000,
        .cycle      = 10000,
        .frequency  = 1000,
    };
}
