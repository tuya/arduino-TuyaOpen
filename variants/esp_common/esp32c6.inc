// ADC1 channel order from soc/adc_channel.h, LEDC order from TuyaOpen tkl_pwm.c.
static const uint8_t adcPins[] = {0, 1, 2, 3, 4, 5, 6};
// Keep LEDC channels 0-3. The TKL routes channels 4 and 5 to flash pins 25 and 26.
static const uint8_t pwmPins[] = {18, 19, 22, 23};

#include "analog.inc"
#include "app_desc.inc"
