// ADC1 channel order from soc/adc_channel.h, LEDC order from TuyaOpen tkl_pwm.c.
static const uint8_t adcPins[] = {0, 1, 2, 3, 4};
static const uint8_t pwmPins[] = {18, 19, 3, 4, 5, 6};

#include "analog.inc"
#include "app_desc.inc"
