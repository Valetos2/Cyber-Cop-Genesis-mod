/* Real-time G: select exposed faces from the map, project in camera space,
 * then sort by signed centre depth and walk the 192-column occlusion strip.
 * Every field is derived from the current input pose. */
typedef struct {
    u16 depth;
    u8 left,right;
    u8 flags,x,z,visible;
    Point v[4];
} Packet;
#define LIMIT 128
static Packet batch[LIMIT];
static Packet *ordered[LIMIT];
static s8 cover[W];
static int count;
typedef struct { int key; Point p; } Corner;
static Corner cache[256];
static u32 generation;
static void reset_cache(void){
    for(int k=0;k<256;k++)cache[k].key=-1;
    generation=0;
}
static inline Point vertex(Camera c,Block b,int j){
    int x=b.x+(j==1 || j==2),z=b.z+(j>=2);
#ifdef NO_CACHE
    return project_grid(c,x,z);
#else
    int id=x+z*81;
    int k=(id&255);
    int key=(int)(id|generation);
    if(cache[k].key!=key){
        cache[k].p=project_grid(c,x,z);
        cache[k].key=key;
    }
    return cache[k].p;
#endif
}
static inline int hidden(Barrier b,int d,int t){
    return b.axis && d>=b.axis+256 && t*b.axis>d*b.lo && (t+256)*b.axis<d*b.hi;
}
static inline Camera adjust(Camera c){
    int x0=c.x>>8,z0=c.z>>8;
    /* 39t04 holds the eye 80 units off adjacent solid blocks. */
    const u8 *local=cells+z0*80+x0;
    if(local[-1])c.x=max(c.x,x0*256+80);
    if(local[1])c.x=min(c.x,x0*256+176);
    if(local[-80])c.z=max(c.z,z0*256+80);
    if(local[80])c.z=min(c.z,z0*256+176);
    return c;
}
static void build(Camera c){
    if((generation+=8192)==0)reset_cache();
    int n=0;
    int x0=c.x>>8,z0=c.z>>8;
    c=adjust(c);
#ifndef FULL_GRID
    int group=(z0-38)*31+x0-27;
    Barrier block[4];
    int disable=0;
    for(int k=0;k<4;k++){
        Barrier b=barriers[group*4+k];
        if(b.lo || b.hi){
            int d=(k<2?c.x:c.z),t=(k<2?c.z:c.x);
            b.axis=k&1?d-b.axis:b.axis-d;
            if(b.axis<256)disable=1;
            b.lo-=t;b.hi-=t;
            if(b.lo>=0 || b.hi<=0)b.axis=0;
        }
        block[k]=b;
    }
    int quadrant=(c.heading>>4)&63;
    unsigned test=1u<<(quadrant&31);
    const u16 *keys=mask_id+mask_base[group];
    for(int ip=zone[group];ip<zone[group+1];ip++){
        unsigned index=potential[ip];
        if(!(test&sectors[2*keys[index&127]+(quadrant>>5)]))continue;
        Block b=nearby[index>>7];
#else
    for(int i=rowbase[max(0,z0-32)];i<rowbase[min(50,z0+33)];i++){
        Block b=blocks[i];
        int dx=b.x-x0,dz=b.z-z0;
        if(dx*dx+dz*dz>32*32)continue;
#endif
        int u=(b.x<<8)-c.x+128,v=(b.z<<8)-c.z+128;
        int dep=(u*c.s+v*c.c)>>15;
        if(dep<=0)dep=100;
        int side=(u*c.c-v*c.s)>>15;
        int lim=(dep>>1)-(dep>>3)+204;
        if(dep>=288 && (side>lim || side<-lim))continue;
#ifndef FULL_GRID
        if(!disable && (hidden(block[u<0],(u<0?-u:u)-128,v-128) ||
                        hidden(block[2+(v<0)],(v<0?-v:v)-128,u-128)))continue;
#endif
        int mask=0;
        /* A ray grazing the exact cell boundary can still produce one
         * column after the MD's signed fixed-point rounding. */
        if(v>=128)mask|=1;
        if(u<=-128)mask|=2;
        if(v<=-128)mask|=4;
        if(u>=128)mask|=8;
        if(dep<288)mask=15;
        mask&=b.sides;
        if(!mask)continue;
        Packet *r=&batch[n];
        int lo=191,hi=0,flags=0;
        for(int j=0;j<4;j++)if(mask&(1<<j)){
            int q=(j+1)&3;
            Point a=vertex(c,b,j),d=vertex(c,b,q);
            if(a.x>=d.x)continue;
            r->v[j]=a;r->v[q]=d;
            lo=min(lo,a.x);hi=max(hi,d.x);
            flags|=1<<j;
        }
        if(!flags||lo>191||hi<0||(hi>=512&&lo< -512))continue;
        r->left=max(lo,0);r->right=min(hi,191);
        r->depth=dep;r->x=b.x;r->z=b.z;r->flags=flags;
        int j=n;
        while(j>0 && ordered[j-1]->depth<dep){ordered[j]=ordered[j-1];j--;}
        ordered[j]=r;
        if(++n==LIMIT)break;
    }
    count=n;
    for(int x=0;x<W;x++)cover[x]=127;
    while(n){
        Packet *r=ordered[--n];
        int vis=r->right-r->left<=1;
        if(!vis){
            s8 dep=(s8)(r->depth>>6);
            for(int x=r->left;x<r->right;x++){
                if(dep<=cover[x]){cover[x]=dep;vis=1;}
            }
        }
        r->visible=vis;
    }
}
static inline void draw_packets(void){
    for(int i=0;i<count;i++){
        Packet *r=ordered[i];
        if(!r->visible||r->depth>=8192)continue;
        for(int j=0;j<4;j++)if(r->flags&(1<<j)){
            Point a=r->v[j],b=r->v[(j+1)&3];
            if(b.x>=0&&a.x<W)wall(a,b,j&1);
        }
    }
}
