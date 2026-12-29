/* Two slots in the cache-through alias. One producer on M and one
 * consumer on S. COMM8 stays nonzero until the displayed bank changes.
 * At most one future camera is in preparation while S owns the other. */
#ifndef ROUTE
#define ROUTE 0
#endif
#ifndef DUAL
#define DUAL 0
#endif
#ifndef LIGHTS
#define LIGHTS 0
#endif
#include "lighting.h"
#ifndef BURST
#define BURST 0
#endif
#ifndef GEOM_ONLY
#define GEOM_ONLY 0
#endif
#define FRAMES (ROUTE==6?1536:(ROUTE==2 || ROUTE==5)?512:449)
#define FENCE() __asm__ volatile ("":::"memory")
#ifndef DETAIL
#define DETAIL 0
#endif
#include "parts.h"
#include "controls.h"
#define INTERACTIVE (ROUTE==7)
typedef struct {
    Camera c;
    int serial,step,when,built,blocks,faces;
    int mode,layer,hidden;
    u16 occlusion[W/2];
    Face job[LIMIT*4+NEXTRA];
} Frame;
_Static_assert(sizeof(Frame)<=0x5000,"slot overflow");
static inline Frame *slot(int i){return (Frame *)(0x26034000u+i*0x5000u);}
static inline void submit_faces(Frame *f){
    f->faces=collect(f->job,f->c,INTERACTIVE?f->layer==ALL:DETAIL);
}
#include "hud.h"
static inline void output_frame(Frame *f){
    int taken=COMM[1];
    if(!GEOM_ONLY){
        if(INTERACTIVE)stats(f);
        heading=f->c.heading;
        clear_view();
        if(INTERACTIVE?f->layer!=MASONRY:(LIGHTS && ROUTE))illumination(f->c);
        if(!ROUTE)exact(f->c);
        else if(DUAL||DETAIL||INTERACTIVE){
            for(int i=0;i<f->faces;i++)paint(&f->job[i]);
        }else draw_packets();
        if(ROUTE)for(int j=0;j<W/2;j++)FB[0x9000+j]=f->occlusion[j];
    }else FENCE();
    COMM[0]=f->serial;
    COMM[3]=0x300+ROUTE;
    COMM[6]=f->c.x;
    COMM[7]=f->c.heading;
    FB[240]=f->serial;FB[241]=f->step;FB[242]=f->c.x;FB[243]=f->c.z;
    FB[244]=f->c.heading;FB[245]=f->blocks;FB[246]=ROUTE+256*DUAL;FB[247]=f->when;
    FB[248]=COMM[1];FB[249]=f->built;FB[250]=taken;FB[251]=f->faces;FB[255]=0x4303;
    if(INTERACTIVE){FB[252]=f->mode;FB[253]=f->layer+f->hidden*16;FB[254]=rate;}
    if(!BURST){
        /* An easy view can finish in the same VBlank as its predecessor.
         * Do not switch banks twice before active scanout resumes. */
        while(FS&0x8000){}
        swap();
    }
}
static inline void consume(void){
    for(;;){
        int job=COMM[4];
        if(job!=1 && job!=2)continue;
        FENCE();
        output_frame(slot(job-1));
        FENCE();
        COMM[4]=0;
    }
}
static inline void run(void){
    unsigned n=0,step=0;
    Pilot user;
    if(INTERACTIVE){
        home(&user);user.previous=0;user.hidden=0;user.chord=0;
        user.mode=TOUR;user.layer=ALL;user.pause=90;
    }
    COMM[4]=0;
    int begin=COMM[1];
    if(BURST){
        while(COMM[1]==begin){}
        begin=COMM[1];
    }
    for(;;){
        int x=7398,z=10006,angle=246;
        if(INTERACTIVE){
            pilot(&user,COMM[2]);
            x=user.x;z=user.z;angle=user.yaw;
            step=user.shown;
        }else if(ROUTE==6){
            u32 m=(step+1)*2654435761u;
            x+=((m>>16)*7169)>>16;
            z=9728+(((m&65535)*768)>>16);
            angle=(m^(m>>11))&1022;
        }else if(ROUTE==2)angle=step*2;
        else if(ROUTE==5){
            x+=(step*2543)%7169;z+=(step*137)%540-200;angle=step*2;
        }else if(ROUTE){
            x+=16*step;
            if(ROUTE==3)angle=256;
            if(ROUTE==4)angle=768;
        }
        Camera c={x,z,sine[angle/2],sine[angle/2+128],angle};
        int index=n&1;
        Frame *f=slot(index);
        f->when=COMM[1];
        f->c=c;f->step=step;f->serial=++n;f->faces=0;
        if(INTERACTIVE){f->mode=user.mode;f->layer=user.layer;f->hidden=user.hidden;}
        if(ROUTE){
            build(c);
            if(DUAL||DETAIL||INTERACTIVE)submit_faces(f);
            for(int j=0;j<W;j+=2)f->occlusion[j/2]=((u8)cover[j]<<8)|(u8)cover[j+1];
        }
        f->blocks=ROUTE?count:46;
        f->built=COMM[1];
        if(DUAL){
            while(COMM[4]){}
            FENCE();
            COMM[4]=index+1;
        }else output_frame(f);
        if(++step==FRAMES)step=0;
        if(BURST && n==FRAMES*BURST){
            if(DUAL)while(COMM[4]){}
            COMM[6]=begin;
            COMM[7]=COMM[1];
            COMM[3]=0x600d;
            for(;;)__asm__ volatile ("nop");
        }
    }
}
