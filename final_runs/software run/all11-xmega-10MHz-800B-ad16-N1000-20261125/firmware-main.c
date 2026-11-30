#include <avr/io.h>
#include <stdint.h>
#include <string.h>
#include <stdlib.h>
extern int bench_encrypt(unsigned char*,unsigned long long*,const unsigned char*,unsigned long long,const unsigned char*,unsigned long long,const unsigned char*,const unsigned char*);
extern int bench_decrypt(unsigned char*,unsigned long long*,const unsigned char*,unsigned long long,const unsigned char*,unsigned long long,const unsigned char*,const unsigned char*);
extern int bench_npub_bytes(void);
extern int bench_abytes(void);
static uint8_t key[16],nonce[32],ad[16],msg[800],ct[816],plain[800];
static unsigned long long clen,plen;
static void tx(uint8_t x){while(!(USARTC0.STATUS&USART_DREIF_bm));USARTC0.DATA=x;}
static uint8_t rx(void){while(!(USARTC0.STATUS&USART_RXCIF_bm));return USARTC0.DATA;}
extern unsigned char __heap_start;
static void paint_stack(void){uint8_t *p=(uint8_t*)(RAMEND-2048+1);uint16_t stop=SP-32;while((uint16_t)p<stop)*p++=0xA7;}
static uint16_t peak_stack(void){uint8_t *p=(uint8_t*)(RAMEND-2048+1);uint16_t stop=SP-32;while((uint16_t)p<stop && *p==0xA7)p++;return RAMEND-(uint16_t)p+1;}
int main(void){
 __malloc_heap_end=(char*)(RAMEND-2048);
 OSC.XOSCCTRL=0;OSC.PLLCTRL=0;OSC.CTRL|=OSC_XOSCEN_bm;while(!(OSC.STATUS&OSC_XOSCRDY_bm));CCP=CCP_IOREG_gc;CLK.CTRL=CLK_SCLKSEL_XOSC_gc;OSC.CTRL=OSC_XOSCEN_bm;
 PORTC.DIRSET=PIN3_bm;PORTC.OUTSET=PIN3_bm;PORTC.DIRCLR=PIN2_bm;
 USARTC0.BAUDCTRLA=978&255;USARTC0.BAUDCTRLB=(0xA<<4)|(978>>8);USARTC0.CTRLC=USART_CHSIZE_8BIT_gc;USARTC0.CTRLB=USART_RXEN_bm|USART_TXEN_bm;
 PORTA.DIRSET=PIN0_bm;PORTA.OUTCLR=PIN0_bm;
 for(uint8_t i=0;i<16;i++){key[i]=i;nonce[i]=0x10+i;ad[i]=0x20+i;}for(uint8_t i=16;i<32;i++)nonce[i]=0x10+i;for(uint16_t i=0;i<800;i++)msg[i]=(uint8_t)i;
 bench_encrypt(ct,&clen,msg,800,ad,16,nonce,key);
 EVSYS.CH0MUX=EVSYS_CHMUX_TCC0_OVF_gc;TCC0.PER=65535;TCC1.PER=65535;TCC1.CTRLA=TC_CLKSEL_EVCH0_gc;
 while(1){uint8_t cmd=rx();if(cmd=='v'){tx('X');tx('8');tx('0');continue;}if(cmd=='o'){uint16_t n=clen;tx(n&255);tx(n>>8);for(uint16_t i=0;i<n;i++)tx(ct[i]);continue;}if(cmd!='e'&&cmd!='d')continue;
 paint_stack();TCC0.CTRLA=0;TCC0.CNT=0;TCC1.CNT=0;TCC0.CTRLA=TC_CLKSEL_DIV1_gc;
 PORTA.OUTSET=PIN0_bm;
 int rc;if(cmd=='e')rc=bench_encrypt(ct,&clen,msg,800,ad,16,nonce,key);else rc=bench_decrypt(plain,&plen,ct,800+bench_abytes(),ad,16,nonce,key);
 PORTA.OUTCLR=PIN0_bm;TCC0.CTRLA=0;uint16_t low=TCC0.CNT,high=TCC1.CNT;uint32_t cycles=((uint32_t)high<<16)|low;
 uint16_t stack=peak_stack();uint16_t n=cmd=='e'?clen:plen;uint32_t hash=2166136261UL;for(uint16_t i=0;i<n;i++){hash^=cmd=='e'?ct[i]:plain[i];hash*=16777619UL;}
 tx(0xA5);tx(cmd);tx((uint8_t)rc);for(uint8_t i=0;i<4;i++)tx(cycles>>(8*i));tx(n&255);tx(n>>8);for(uint8_t i=0;i<4;i++)tx(hash>>(8*i));tx(stack&255);tx(stack>>8);
 }
}
