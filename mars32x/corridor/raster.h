/* 39t04 solid PAN, camera Y=231 and horizon=69. Y increases upwards. */
typedef struct { u8 x,z,xx,zz; } Edge;
typedef struct { u8 order,x,y,n,color; } Run;
typedef struct { int x,z,lo,hi; } Point;
typedef struct { int x,z,s,c,heading; } Camera;
typedef struct { u8 x,z,sides,reserved; } Block;
typedef struct { s16 axis,lo,hi; } Barrier;
typedef struct { u16 x,y,z,offset; u8 w,h,ground,reserved; } Prop;
#include "scene.h"
#define COUNT(a) ((int)(sizeof(a)/sizeof((a)[0])))
#ifndef SPLIT
#define SPLIT 0
#endif
#if SPLIT
/* Fixed callee-saved registers are private to each SH-2. This benchmark
 * confines all stores, including edge writes, to a 96-column strip. */
register int first_column __asm__("r13");
register int heading __asm__("r12");
#define X0 first_column
#define X1 (first_column+96)
#else
static int heading;
#define X0 0
#define X1 W
#endif
static inline int max(int a,int b){return a>b?a:b;}
static inline int min(int a,int b){return a<b?a:b;}
static inline int clamp(int x,int a,int b){return min(max(x,a),b);}
/* Unsigned reciprocal multiplication, exact after at most one increment.
 * Valid on SH-2 (DMULU.L + MACH) and on the desktop check build. */
static inline int quot(int dividend,int divisor){
#ifndef SLOW_DIV
    if(divisor==1)return dividend;
    if((unsigned)divisor<COUNT(recip)){
        u32 n=dividend<0?0u-(u32)dividend:(u32)dividend;
        u32 q=((unsigned long long)n*recip[divisor])>>32;
        q+=(n-q*divisor >= (u32)divisor);
        return dividend<0?-(int)q:(int)q;
    }
#endif
    return dividend/divisor;
}
static inline void span(int a,int b,int y,int c){
    int lo=max(X0,min(a,b)),hi=min(X1-1,max(a,b));
    if(lo>hi)return;
    volatile u8 *dst=VIEW+(127-y)*PITCH;
#ifdef BYTE_SPANS
    for(int x=lo;x<=hi;x++)dst[x]=c;
#else
    u32 ink=(u32)c*0x01010101u;
    int x=lo;
    while((x&3)&&x<=hi)dst[x++]=c;
    for(;x+3<=hi;x+=4)*(volatile u32 *)(dst+x)=ink;
    for(;x<=hi;x++)dst[x]=c;
#endif
}
static inline void slope(int xa,int xb,int ya,int yb,int sign,int color){
    if(ya==yb)return;
    if((yb-ya)*sign<0){
        int t=xa;xa=xb;xb=t;
        t=ya;ya=yb;yb=t;
    }
    int n=(yb-ya)*sign;
    int first=max(1,sign==1?-ya:ya-127);
    int last=min(n,sign==1?127-ya:ya);
    if(first>last)return;
    int delta=quot((xa-xb)*65536,n+1);
    int x=xa*65536-first*delta;
    for(int i=first;i<=last;i++,x-=delta)span(x>>16,xb,ya+i*sign,color);
}
static inline void band(int x,int xx,int y,int end,int color){
#if defined(SLOW_BAND) || defined(BYTE_SPANS)
    for(;y<=end;y++)span(x,xx,y,color);
#else
    int l=max(X0,min(x,xx)),r=min(X1-1,max(x,xx))+1;
    if(l>=r || y>end)return;
    volatile u8 *dst=VIEW+(127-end)*PITCH;
    u32 ink=(u32)color*0x01010101u;
    int rows=end-y+1;
    /* Handle the unaligned ends once for the whole rectangle. */
    if(l&1){
        for(int i=0;i<rows;i++)dst[l+i*PITCH]=color;
        l++;
    }
    if(l>=r)return;
    if(r&1){
        --r;
        for(int i=0;i<rows;i++)dst[r+i*PITCH]=color;
    }
    if(l>=r)return;
    if(l&2){
        for(int i=0;i<rows;i++)*(volatile u16 *)(dst+l+i*PITCH)=(u16)ink;
        l+=2;
    }
    if(l>=r)return;
    if(r&2){
        r-=2;
        for(int i=0;i<rows;i++)*(volatile u16 *)(dst+r+i*PITCH)=(u16)ink;
    }
    if(l>=r)return;
    int blocks=(r-l)>>2;
    for(int i=0;i<rows;i++){
        volatile u32 *d=(volatile u32 *)(dst+l+i*PITCH);
        int n=blocks;
        while(n>=8){
            d[0]=ink;d[1]=ink;d[2]=ink;d[3]=ink;
            d[4]=ink;d[5]=ink;d[6]=ink;d[7]=ink;
            d+=8;n-=8;
        }
        while(n--)*d++=ink;
    }
#endif
}
static void quad(int x,int xx,int l,int h,int ll,int hh,int color){
    int y=max(max(l,ll),0),end=min(min(h,hh),127);
    band(x,xx,y,end,color);
    slope(x,xx,h,hh,1,color);
    slope(x,xx,l,ll,-1,color);
}
static inline Point project(Camera cam,int x,int z){
    int u=x-cam.x,v=z-cam.z;
    int depth=(u*cam.s+v*cam.c)>>15;
    int side=(u*cam.c-v*cam.s)>>15;
    int t=depth<=0?100:depth;
    int px=quot(side*256,t);
    if(px>32671)px=32512;
    if(px< -32768)px=-32512;
    return (Point){96+px,t,69-min(32512,quot(231*256,t)),69+min(32512,quot(281*256,t))};
}
static inline Point project_grid(Camera c,int x,int z){return project(c,x*256,z*256);}
static inline void stripe(Point a,int far,int *lo,int *hi){
    if(far){
        int mul=inverse[(a.z-3584)>>4];
        *lo=69+((-71*mul)>>16);
        *hi=69+((-39*mul)>>16);
    }else{
        int dy=a.hi-a.lo;
        *lo=a.lo+((dy*5)>>4);
        *hi=a.lo+((dy*3)>>3);
    }
}
static inline void seam(Point a,int far){
    if(a.x<X0 || a.x>=X1)return;
    int low=max(0,a.lo),high=min(127,a.hi);
#ifndef READ_EDGES
    /* Both vertical edges are covered by the fresh opaque quad. The near
     * stripe never protects ink, so no frame-buffer read is necessary. */
    if(!far){
        for(int y=low;y<=high;y++)VIEW[(127-y)*PITCH+a.x]=1;
        return;
    }
#endif
    for(int y=low;y<=high;y++){
        volatile u8 *p=VIEW+(127-y)*PITCH+a.x;
        u8 c=*p;
        if(c>=2 && c<=7 && !(far && (c==3 || c==4)))*p=1;
    }
}
static void wall(Point a,Point b,int vertical){
    int far=a.z>=4096 && a.z<8448 && b.z>=3584 && b.z<8704;
    int tone=shades[min(37,a.z>>8)];
    quad(a.x,b.x,a.lo,a.hi,b.lo,b.hi,tone);
    int l,h,ll,hh;
    stripe(a,far,&l,&h);
    stripe(b,far,&ll,&hh);
    int xa=a.x,xb=b.x;
    if(a.z==100 || b.z==100){
        int sn=sine[heading/2],cs=sine[heading/2+128];
        if(vertical){int t=sn;sn=cs;cs=-t;}
        if(a.z==100 && b.z==100){
            if(sn<=-256 || sn>=256)goto edges;
        }else if(sn){
            int van=96+cs*256/sn;
            int x=a.z==100?b.x:a.x;
            int bound=a.z==100?0:191;
            if(x!=van && van>=-32768 && van<=32767 && x-van>=-32768 && x-van<=32767){
                int low=69+((a.z==100?ll:l)-69)*(bound-van)/(x-van);
                int high=69+((a.z==100?hh:h)-69)*(bound-van)/(x-van);
                if(low>=-32768 && low<=32767 && high>=-32768 && high<=32767){
                    if(a.z==100){xa=bound;l=low;h=high;}
                    else {xb=bound;ll=low;hh=high;}
                }
            }
        }
    }
    if(xb<xa || max(h,hh)<0 || min(l,ll)>127)goto edges;
    if((h<ll || hh<l) && xb>xa){
        /* Adjacent illuminated intervals no longer intersect. The MD changes
         * to a column interpolator here instead of drawing two triangles. */
        int dx=xb-xa;
        int dh=quot((hh-h)*65536,dx),dl=quot((ll-l)*65536,dx);
        int start=max(xa,X0),end=min(xb,X1-1);
        int yh=h*65536+(start-xa)*dh,yl=l*65536+(start-xa)*dl;
        for(int x=start;x<=end;x++,yh+=dh,yl+=dl)
            for(int y=max(0,yl>>16);y<=min(127,yh>>16);y++)VIEW[(127-y)*PITCH+x]=tone+1;
    }else quad(xa,xb,l,h,ll,hh,tone+1);
edges:
    seam(a,a.z>=4096);
    seam(b,a.z>=4096);
}
static inline void clear_view(void){
    for(int y=0;y<H;y++){
        volatile u32 *d=(volatile u32 *)(VIEW+y*PITCH+X0);
#ifdef SLOW_CLEAR
        for(int x=0;x<(X1-X0)/4;x++)d[x]=0;
#else
        for(int x=0;x<(X1-X0)/4;x+=12){
            d[0]=0;d[1]=0;d[2]=0;d[3]=0;d[4]=0;d[5]=0;
            d[6]=0;d[7]=0;d[8]=0;d[9]=0;d[10]=0;d[11]=0;d+=12;
        }
#endif
    }
}
static void exact(Camera cam){
    int k=0;
    for(int j=0;j<=COUNT(sample);j++){
        while(k<COUNT(sprites) && sprites[k].order==j){
            Run r=sprites[k++];
            span(r.x,r.x+r.n-1,127-r.y,r.color);
        }
        if(j==COUNT(sample))break;
        Edge e=sample[j];
        Point l=project_grid(cam,e.x,e.z),r=project_grid(cam,e.xx,e.zz);
        wall(l,r,e.x==e.xx);
    }
}
