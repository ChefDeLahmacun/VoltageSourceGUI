#include <avr/io.h>
#include <util/delay.h>
#include <stdlib.h> 
#include <string.h>
#include <stdio.h>
#include "debug.h"

#define CPU_FREQ 12000000UL //Il-Matto Freq
volatile float kp = 1.5;   
volatile float ki = 0.5;  
volatile float kd = 0.1;
volatile float integral_sum = 0;

volatile int16_t target_mv = 2200;
int32_t last_error = 0;

char rx_buffer[32];
uint8_t rx_pos = 0;

void init_pwm_dac() {
    DDRD |= _BV(PD5);
    ICR1H = 0x05;
    ICR1L = 0xDB;

    TCCR1A |= _BV(WGM11) | _BV(COM1A1);
    TCCR1B |= _BV(WGM13) | _BV(WGM12) | _BV(CS11);

    //set initial duty cycle to 50%
    OCR1AH = 0x02;
    OCR1AL = 0xEE;
}

void init_adc() {
    ADMUX = 0;
    ADCSRA |= _BV(ADEN) | _BV(ADPS2) | _BV(ADPS1) | _BV(ADPS0); // delete adps0 to change to 64 prescaler
}

void set_duty(uint16_t duty) {
    if (duty > 1499) duty = 1499;
    if (duty < 0) duty = 0;

    OCR1AH = (uint8_t)(duty >> 8);
    OCR1AL = (uint8_t)(duty & 0xFF);
}

uint16_t read_mv() {
    ADCSRA |= _BV(ADSC);
    while(ADCSRA & _BV(ADSC)) {} //wait until adc ends

    uint8_t lowByte = ADCL;
    uint8_t highByte = ADCH;
    uint16_t adc = (highByte << 8) + lowByte;

    uint32_t mv = ((uint32_t)adc * 3300) / 1024;
    return (uint16_t)mv;
}

void check_commands() {
    if(UCSR0A & _BV(RXC0)) {
        char c = UDR0;

        if(c == '\n' || c == '\r') {
            rx_buffer[rx_pos] = '\0';
            char cmd = rx_buffer[0];
            float val = atof(&rx_buffer[1]);

            if(cmd == 'S' || cmd == 's') {
                target_mv = (int16_t)val;
                printf("Target mv set to %dmV\n", target_mv);
            }

            else if(cmd == 'P' || cmd == 'p') {
                kp = val;
                int kp_int = (int)kp;
                int kp_dec = (int)(100 * (kp-kp_int) + 0.5);

                printf("Kp set to %d.%02d\n", kp_int, kp_dec);
            }

            else if(cmd == 'I' || cmd == 'i') {
                ki = val;
                int ki_int = (int)ki;
                int ki_dec = (int)(100 * (ki-ki_int) + 0.5);

                integral_sum = 0;
                printf("Ki set to %d.%02d\n", ki_int, ki_dec);
            }

            else if(cmd == 'D' || cmd == 'd') {
                kd = val;
                int kd_int = (int)kd;
                int kd_dec = (int)(100 * (kd-kd_int) + 0.5);

                printf("Kd set to %d.%02d\n", kd_int, kd_dec);
            }

            else {
                printf("Unknown Command\n");
            }

            rx_pos = 0;
        }

        else if(rx_pos < 31) {
            rx_buffer[rx_pos++] = c;
        }
    }
}

void run_pid() {
    uint32_t actual_value = read_mv();
    uint32_t error = target_mv - actual_value;

    float p_term = error * kp;

    float i_term = (ki*error*0.05);

    if (i_term > 1000) {
    i_term = 1000;
    }
    if (i_term < -1000) {
        i_term = -1000;
    }

    float d_term = kd * (error-last_error) /0.05;
    last_error = error;


    int32_t base_pwm = ((int32_t)target_mv * 1499) / 3300;
    int32_t output =  base_pwm + (int32_t)(p_term + i_term + d_term);

    set_duty((int16_t) output);
}

int main() {
	init_debug_uart0();
    
    init_pwm_dac();
    init_adc();

    uint16_t mv_out;
    uint16_t loopcount = 0;

    for(;;) {
        check_commands();
        run_pid();

        loopcount++;

        if(loopcount >= 10) {
            mv_out = read_mv();
            printf("%5dmV\n", mv_out);
            loopcount = 0;
        }
        
        _delay_ms(50);
    }
    return 0;
}