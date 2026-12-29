/* Standalone 32X test. Only SDRAM and the private back bank after boot. */
typedef unsigned char u8;
typedef signed char s8;
typedef unsigned short u16;
typedef signed short s16;
typedef unsigned int u32;
typedef signed int s32;
#define REG16(x) (*(volatile u16 *)(x))
#define VDP REG16(0x20004100)
#define FS REG16(0x2000410a)
#define CRAM ((volatile u16 *)0x20004200)
#define FB ((volatile u16 *)0x24000000)
#define COMM ((volatile u16 *)0x20004020)
#define W 192
#define H 128
#define PITCH 320
#define SCREEN ((volatile u8 *)0x24000200)
#define VIEW (SCREEN+48*PITCH+64)

static void bank_init(void){
    volatile u32 *p=(volatile u32 *)SCREEN;
    for(int y=0;y<224;y++)FB[y]=256+y*160;
    for(int y=224;y<256;y++)FB[y]=0;
    for(int x=0;x<224*80;x++)p[x]=0x10101010;
}
static void swap(void){
    u16 next=(FS&1)^1;
    FS=next;
    while((FS&1)!=next){}
}
#include "raster.h"
#include "live.h"
#include "pipeline.h"
void main_s(void){
    while(COMM[4]!=0x31){}
    COMM[1]=0;
    REG16(0x20004016)=0;
    *(volatile u8 *)0x20004001=8;
    __asm__ volatile ("ldc %0,sr"::"r"(0xb0):"memory");
    if(DUAL && INTERACTIVE)stats_reset();
    COMM[5]=0x52;
    if(DUAL)consume();
    for(;;)__asm__ volatile("nop");
}
void main_m(void){
    while(COMM[5]!=0x52){}
    VDP=0;
    CRAM[16]=0x8421;
    if(INTERACTIVE){
        for(int i=0;i<COUNT(colors);i++)CRAM[BG+i]=colors[i];
        if(!DUAL)stats_reset();
    }
    for(int i=0;i<16;i++)CRAM[i]=palette[i];
    bank_init();
    swap();
    bank_init();
    VDP=1;
    reset_cache();
    run();
}
