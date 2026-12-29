/* 39t04 solid PAN, camera Y=231 and horizon=69. Y increases upwards. */
typedef struct { u8 x,z,xx,zz; } Edge;
typedef struct { u8 order,x,y,n,color; } Run;
typedef struct { int x,z,lo,hi; } Point;
typedef struct { int x,z,s,c; } Camera;
#include "scene.h"
#define COUNT(a) ((int)(sizeof(a)/sizeof((a)[0])))
static inline int max(int a,int b){return a>b?a:b;}
static inline int min(int a,int b){return a<b?a:b;}
static inline int clamp(int x,int a,int b){return min(max(x,a),b);}
static inline void span(int a,int b,int y,int c){
    int lo=max(0,min(a,b)),hi=min(W-1,max(a,b));
    if(lo>hi)return;
    volatile u8 *dst=VIEW+(127-y)*PITCH;
    for(int x=lo;x<=hi;x++)dst[x]=c;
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
    int delta=((xa-xb)*65536)/(n+1);
    int x=xa*65536-first*delta;
    for(int i=first;i<=last;i++,x-=delta)span(x>>16,xb,ya+i*sign,color);
}
static void quad(int x,int xx,int l,int h,int ll,int hh,int color){
    int y=max(max(l,ll),0),end=min(min(h,hh),127);
    for(;y<=end;y++)span(x,xx,y,color);
    slope(x,xx,h,hh,1,color);
    slope(x,xx,l,ll,-1,color);
}
static inline Point project(Camera cam,int x,int z){
    int u=x*256-cam.x,v=z*256-cam.z;
    int depth=(u*cam.s+v*cam.c)>>15;
    int side=(u*cam.c-v*cam.s)>>15;
    int t=max(1,depth);
    return (Point){96+(side*256)/t,depth,69-231*256/t,69+281*256/t};
}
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
    if((unsigned)a.x>=W)return;
    int low=max(0,a.lo),high=min(127,a.hi);
    for(int y=low;y<=high;y++){
        volatile u8 *p=VIEW+(127-y)*PITCH+a.x;
        u8 c=*p;
        if(c>=2 && c<=7 && !(far && (c==3 || c==4)))*p=1;
    }
}
static void wall(Point a,Point b){
    int far=a.z>=4096 && a.z<8448 && b.z>=3584 && b.z<8704;
    int tone=shades[min(37,a.z>>8)];
    quad(a.x,b.x,a.lo,a.hi,b.lo,b.hi,tone);
    int l,h,ll,hh;
    stripe(a,far,&l,&h);
    stripe(b,far,&ll,&hh);
    quad(a.x,b.x,l,h,ll,hh,tone+1);
    seam(a,a.z>=4096);
    seam(b,a.z>=4096);
}
static inline void clear_view(void){
    for(int y=0;y<H;y++){
        volatile u32 *d=(volatile u32 *)(VIEW+y*PITCH);
        for(int x=0;x<W/4;x++)d[x]=0;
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
        Point l=project(cam,e.x,e.z),r=project(cam,e.xx,e.zz);
        wall(l,r);
    }
}
