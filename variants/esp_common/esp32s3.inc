// ADC1 channel order from soc/adc_channel.h, LEDC order from TuyaOpen tkl_pwm.c.
static const uint8_t adcPins[] = {1, 2, 3, 4, 5, 6, 7, 8, 9, 10};
static const uint8_t pwmPins[] = {18, 19, 38, 39, 40, 41};

#include "analog.inc"
#include "app_desc.inc"
