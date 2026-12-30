/* Live PAN renderer. Geometry, visibility, actor state and input are the
 * game's. Adapt the G03 span and stripe math to packed Genesis tile columns.
 * Each layer ends at a real MD callback. Never colour over a foreground prop. */
typedef unsigned char u8;
typedef unsigned short u16;
typedef short s16;
typedef unsigned int u32;
#include "tables.h"
typedef struct { int x,z,lo,hi; } Point;
enum { W=192, H=128, WORDS=3072, END=0xffff, OUT=0x1000, MAX=0x8000 };
static u32 tiles[WORDS];
static int first[24],last[24];
static int eye,horizon,heading,vertical,horizontal,edge,shades[38],lines[8];
static inline int min(int a,int b){return a<b?a:b;}
static inline int max(int a,int b){return a>b?a:b;}
static inline int quot(int a,int b){
    if(b==1)return a;
    if((unsigned)b < sizeof recip/sizeof *recip){
        u32 n=a<0?0u-(u32)a:(u32)a;
        u32 q=((unsigned long long)n*recip[b])>>32;
        q+=(n-q*b>=(u32)b);
        return a<0?-(int)q:(int)q;
    }
    return a/b;
}
static inline void mark(int k,int a,int b){
    first[k]=min(first[k],a);
    last[k]=max(last[k],b);
}
static inline void strip(int k,int top,int bottom,u32 mask,u32 ink){
    u32 *p=tiles+128*k;
    mark(k,top,bottom);
    if(mask==~0u){
        for(int i=top;i<=bottom;i++)p[i]=ink;
    }else{
        ink&=mask;
        for(int i=top;i<=bottom;i++)p[i]=(p[i]&~mask)|ink;
    }
}
static inline void band(int a,int b,int y,int end,int ink){
    int l=max(0,min(a,b)),r=min(W-1,max(a,b));
    if(l>r || y>end)return;
    const u32 c=(u32)ink*0x11111111u;
    int i=l>>3,j=r>>3;
    u32 left=~0u>>((l&7)*4),right=~0u<<((7-(r&7))*4);
    int top=127-end,bot=127-y;
    if(i==j)strip(i,top,bot,left&right,c);
    else{
        strip(i,top,bot,left,c);
        for(++i;i<j;i++)strip(i,top,bot,~0u,c);
        strip(j,top,bot,right,c);
    }
}
static inline void slope(int xa,int xb,int ya,int yb,int sign,int color){
    if(ya==yb)return;
    if((yb-ya)*sign<0){
        int t=xa;xa=xb;xb=t;
        t=ya;ya=yb;yb=t;
    }
    int n=(yb-ya)*sign;
    int lo=max(1,sign==1?-ya:ya-127),hi=min(n,sign==1?127-ya:ya);
    if(lo>hi)return;
    int delta=quot((xa-xb)*65536,n+1);
    int x=xa*65536-lo*delta;
    for(int i=lo;i<=hi;i++,x-=delta)
        band(x>>16,xb,ya+i*sign,ya+i*sign,color);
}
static void quad(int x,int xx,int l,int h,int ll,int hh,int color){
    band(x,xx,max(max(l,ll),0),min(min(h,hh),127),color);
    slope(x,xx,h,hh,1,color);
    slope(x,xx,l,ll,-1,color);
}
static inline void stripe(Point a,int far,int *lo,int *hi){
    if(far){
        int mul=inverse[(a.z-3584)>>4];
        *lo=horizon+(((160-eye)*mul)>>16);
        *hi=horizon+(((192-eye)*mul)>>16);
    }else{
        int dy=a.hi-a.lo;
        *lo=a.lo+((dy*5)>>4);
        *hi=a.lo+((dy*3)>>3);
    }
}
static void seam(Point a,int far){
    if((unsigned)a.x>=W)return;
    int top=max(0,127-a.hi),bottom=min(127,127-a.lo);
    if(top>bottom)return;
    int k=a.x>>3,s=(7-(a.x&7))*4;
    u32 mask=15u<<s,ink=(u32)edge<<s;
    u32 *p=tiles+k*128;
    mark(k,top,bottom);
    for(int y=top;y<=bottom;y++){
        u32 v=p[y],c=(v>>s)&15;
        if(c>=2 && c<=7 && !(far && (c==3 || c==4)))p[y]=(v&~mask)|ink;
    }
}
static void wall(Point a,Point b,int side){
    if(max(a.x,b.x)<0 || min(a.x,b.x)>=W || max(a.hi,b.hi)<0 || min(a.lo,b.lo)>127)return;
    int far=a.z>=4096 && a.z<8448 && b.z>=3584 && b.z<8704;
    int tone=shades[min(37,a.z>>8)],color=lines[tone];
    quad(a.x,b.x,a.lo,a.hi,b.lo,b.hi,tone);
    if(!horizontal)goto edges;
    int l,h,ll,hh;
    stripe(a,far,&l,&h);stripe(b,far,&ll,&hh);
    int xa=a.x,xb=b.x;
    if(a.z==100 || b.z==100){
        int sn=sine[heading/2],cs=sine[heading/2+128];
        if(side){int t=sn;sn=cs;cs=-t;}
        if(a.z==100 && b.z==100){
            if(sn<=-256 || sn>=256)goto edges;
        }else if(sn){
            int van=96+cs*256/sn;
            int x=a.z==100?b.x:a.x;
            int bound=x<(a.z==100?a.x:b.x)?191:0;
            if(x!=van && van>=-32768 && van<=32767 && x-van>=-32768 && x-van<=32767){
                int low=horizon+((a.z==100?ll:l)-horizon)*(bound-van)/(x-van);
                int high=horizon+((a.z==100?hh:h)-horizon)*(bound-van)/(x-van);
                if(low>=-32768 && low<=32767 && high>=-32768 && high<=32767){
                    if(a.z==100){xa=bound;l=low;h=high;}
                    else {xb=bound;ll=low;hh=high;}
                }
            }
        }
    }
    if(xb<xa || max(h,hh)<0 || min(l,ll)>127)goto edges;
    if((h<ll || hh<l) && xb>xa){
        int dx=xb-xa;
        int dh=quot((hh-h)*65536,dx),dl=quot((ll-l)*65536,dx);
        int start=max(xa,0),end=min(xb,W-1);
        int yh=h*65536+(start-xa)*dh,yl=l*65536+(start-xa)*dl;
        for(int x=start;x<=end;x++,yh+=dh,yl+=dl)
            band(x,x,max(0,yl>>16),min(127,yh>>16),color);
    }else quad(xa,xb,l,h,ll,hh,color);
edges:
    if(vertical){seam(a,a.z>=4096 && horizontal);seam(b,a.z>=4096 && horizontal);}
}
static inline void block(const u16 *p){
    for(int k=0;k<4;k++){
        const s16 *l=(const s16 *)p+k*4,*r=(const s16 *)p+((k+1)&3)*4;
        if(l[3]<0)continue;
        Point a={l[0],l[3],l[1],l[2]},b={r[0],r[3]&32767,r[1],r[2]};
        wall(a,b,k&1);
    }
}
#ifdef GAME05
static u16 pending[171];
static int pending_count;
#endif
/* Zero nibbles are holes. Output runs of up to 32 completely opaque
 * longwords, plus mask/ink pairs at boundaries, in the MD's own layout. */
static int emit(volatile u16 *fb,int at){
#ifdef GAME05
    int covers=pending_count;
#endif
    for(int i=0;i<24;i++){
        int n=0,tag=0;
#ifdef GAME05
        if(first[i] || last[i]!=127)covers=0;
#endif
        int end=128*i+last[i];
        for(int j=128*i+first[i];j<=end;j++){
            u32 v=tiles[j];
            if(!v){
#ifdef GAME05
                covers=0;
#endif
                if(n)fb[tag]=(u16)(-2*n);
                n=0;continue;
            }
            tiles[j]=0;
            if(at>MAX-8)return 0;
            u32 nz=v|(v>>1);
            nz=(nz|(nz>>2))&0x11111111u;
            if(nz==0x11111111u){
                if(j+5<=end && tiles[j+1]==v && tiles[j+2]==v && tiles[j+3]==v &&
                   tiles[j+4]==v && tiles[j+5]==v){
                    if(n)fb[tag]=(u16)(-2*n);
                    n=0;
                    int start=j;
                    while(j<end && j<start+31 && tiles[j+1]==v)tiles[++j]=0;
                    fb[at++]=0x4000+start*4;
                    fb[at++]=(u16)(-2*(1+j-start));
                    fb[at++]=v>>16;fb[at++]=v;
                    continue;
                }
                if(!n){fb[at++]=j*4;tag=at++;}
                if(++n==32){fb[tag]=(u16)-64;n=0;}
            }else{
#ifdef GAME05
                covers=0;
#endif
                if(n)fb[tag]=(u16)(-2*n);
                n=0;
                u32 mask=~(nz*15);
                fb[at++]=0x8000+j*4;
                fb[at++]=mask>>16;fb[at++]=mask;
            }
            fb[at++]=v>>16;fb[at++]=v;
        }
        if(n)fb[tag]=(u16)(-2*n);
        first[i]=128;last[i]=-1;
    }
#ifdef GAME05
    if(covers){
        while(pending_count)fb[pending[--pending_count]]|=0x2000;
    }
#endif
    return at;
}
static void setup(volatile u16 *fb){
    heading=fb[2]&1023;eye=(s16)fb[3];horizon=(s16)fb[4];
    horizontal=!(fb[5]>>8);vertical=!(fb[6]>>8);
    volatile u16 *pal=fb+7;
    edge=pal[1]==0x222?1:9;
    int alt=pal[5]==0xeca && pal[6]==0x888;
    int bank=alt?(pal[10]==0x660?2:1):0;
    for(int i=0;i<38;i++)shades[i]=curve[bank*38+i];
    for(int i=2;i<=6;i++){
        int j=i+1;
        if(alt)j=min(7,i+2);
        else while(j<7 && pal[j]==pal[i])j++;
        lines[i]=j;
    }
    for(int i=0;i<24;i++){first[i]=128;last[i]=-1;}
    for(int i=0;i<WORDS;i++)tiles[i]=0;
}
int render(volatile u16 *fb){
    setup(fb);
#ifdef GAME05
    pending_count=0;
#endif
    int at=OUT,pos=128,dirty=0;
    for(int i=0;i<=171;i++){
        int op=fb[pos++];
        if(!op){
            u16 p[16];
            for(int j=0;j<16;j++)p[j]=fb[pos++];
            block(p);
            dirty=1;
        }else{
            if(dirty){at=emit(fb,at);if(!at)return 5;dirty=0;}
            if(at>MAX-4)return 5;
            if(op==END){
#ifdef GAME05
                pending_count=0;
#endif
                fb[at]=END;
                fb[0]=~fb[1];
                return 4;
            }
            if(op<0x4fdc || op>0x5284 || (op&3))return 5;
#ifdef GAME05
            if(pending_count>=171)return 5;
            pending[pending_count++]=at;
#endif
            fb[at++]=op|0x8000;
            fb[at++]=fb[pos++];
        }
    }
    return 5;
}
#include "project.h"
int draw_game(void){
    volatile u16 *fb=(volatile u16 *)0x24010000u;
    if(fb[0]==0xfffe)return project_world(fb);
    return render(fb);
}

/* The MD sends the selected animation columns and its exact two scaling
 * tables. Group by 8 output pixels, reuse repeated source scanlines. */
void draw_sprite(void){
    volatile u16 *fb=(volatile u16 *)0x24001000u;
    int x=fb[0],y=127-fb[1],w=fb[2],h=fb[3]+1,sw=fb[4],sh=fb[5];
    /* A 4 KiB frame here would overlap the slave's interrupt stack. */
    static u8 sx[192],sy[128];
#ifdef GAME05
    /* Each entry is one unscaled frame of packed column pairs. The
       initialised tag array is loaded on every cold start and reset. */
    static u8 cache[32][32][124];
    static u32 tags[32]={~0u};
    static u16 shapes[32];
    volatile u16 *hints=(volatile u16 *)0x2400f000u;
    u32 key=((u32)fb[6]<<16)|fb[7];
    int slot=fb[8]&31,upload=fb[9];
    u8 (*art)[124]=cache[slot];
    int q=10,dy=0;
    int shape=sw*256+sh;
#else
    static u8 art[32][124];
    int q=6,dy=0;
#endif
    fb[0]=0;
    if(!w || x+w>192 || y<0 || y+h>128 || (sw!=32 && sw!=64) || sh>120)return;
    for(int i=0;i<w;i++){
        int s=fb[q++];
        if(s>=sw)return;
        sx[i]=s;
    }
    for(int i=0;i<h;i++){
        dy+=fb[q++];
        if(dy>sh)return;
        sy[i]=dy;
    }
#ifdef GAME05
    if(!upload && (!key || key!=tags[slot] || shape!=shapes[slot])){
        hints[2*slot]=hints[2*slot+1]=0;
        return;
    }
    if(upload){
#endif
    for(int k=0;k<sw/2;k++){
        int pad=fb[q++]&1;
        for(int j=0;j<(sh+2)/2+1;j++){
            int v=fb[q++];
            if(j || !pad)art[k][2*j-pad]=v>>8;
            art[k][2*j+1-pad]=v;
        }
    }
#ifdef GAME05
        if(key>=0x400000)key=0;
        tags[slot]=key;
        shapes[slot]=shape;
        hints[2*slot]=key>>16;hints[2*slot+1]=key;
    }
#endif
    for(int i=0;i<24;i++){first[i]=128;last[i]=-1;}
    int end=x+w;
    for(int k=x>>3;k*8<end;k++){
        u32 *p=tiles+128*k+y;
        int l=max(x,k*8),r=min(end,k*8+8);
        mark(k,y,y+h-1);
        int prev=-1;
        u32 row=0;
        for(int j=0;j<h;j++){
            int t=sy[j];
            if(t!=prev){
                row=0;
                for(int i=l;i<r;i++){
                    int s=sx[i-x];
                    unsigned ink=art[s>>1][t];
                    ink=(s&1)?ink&15:ink>>4;
                    row=(row<<4)|ink;
                }
                row<<=(k*8+8-r)*4;
                prev=t;
            }
            p[j]=row;
        }
    }
    int at=emit(fb,OUT);
    fb[at]=END;
    fb[0]=1;
    (void)fb[0];
}
