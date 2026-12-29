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
    for(int x=0;x<224*80;x++)p[x]=0x10101010;
}
static void swap(void){
    u16 next=(FS&1)^1;
    FS=next;
    while((FS&1)!=next){}
}
void main_s(void){
    while(COMM[4]!=0x31){}
    COMM[1]=0;
    REG16(0x20004016)=0;
    *(volatile u8 *)0x20004001=8;
    __asm__ volatile ("ldc %0,sr"::"r"(0xb0):"memory");
    COMM[5]=0x52;
    for(;;)__asm__ volatile("nop");
}
#include "raster.h"
#include "live.h"
#ifndef ROUTE
#define ROUTE 0
#endif
static void run(void){
    unsigned n=0,step=0;
    for(;;){
        int x=7398,z=10006,angle=246;
        int len=(ROUTE==2 || ROUTE==5)?512:449;
        if(ROUTE==2)angle=step*2;
        else if(ROUTE==5){
            x+=(step*2543)%7169;z+=(step*137)%540-200;angle=step*2;
        }else if(ROUTE){
            x+=16*step;
            if(ROUTE==3)angle=256;
            if(ROUTE==4)angle=768;
        }
        Camera c={x,z,sine[angle/2],sine[angle/2+128],angle};
        heading=angle;
        int started=COMM[1];
        clear_view();
        int t=COMM[1];
        if(ROUTE){build(c);t=COMM[1];draw_packets();}
        else exact(c);
        if(ROUTE)for(int j=0;j<W;j+=2)FB[0x9000+j/2]=((u8)cover[j]<<8)|(u8)cover[j+1];
        COMM[0]=++n;
        COMM[3]=0x300+ROUTE;
        COMM[6]=c.x;
        COMM[7]=angle;
        FB[240]=n;FB[241]=step;FB[242]=x;FB[243]=z;
        FB[244]=angle;FB[245]=ROUTE?count:46;FB[246]=ROUTE;FB[247]=started;
        FB[248]=COMM[1];FB[249]=t;FB[255]=0x4303;
        swap();
        if(++step>=(unsigned)len)step=0;
    }
}
void main_m(void){
    while(COMM[5]!=0x52){}
    VDP=0;
    CRAM[16]=0x8421;
    for(int i=0;i<16;i++)CRAM[i]=palette[i];
    bank_init();
    swap();
    bank_init();
    VDP=1;
    run();
}
