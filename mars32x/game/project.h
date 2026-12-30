/* Predict candidates from the last visit to this hidden bank. The 68000
 * still walks the actual level, checks occluders and allocates every slot.
 * No table entry survives a change of camera without fresh projection. */
typedef struct { int key;Point point; } Cache;
static Cache corners[256];
static int px,pz,py,sn,cs,level;
static inline int height(int y,int z){
    int v=quot(y*256,z);
    if(v>32697)v=32512;
    if(v< -32768)v=-32512;
    return (s16)(level+v);
}
static inline Point vertex(int x,int z){
    int id=x+81*z;
    Cache *slot=&corners[id&255];
    if(slot->key==id)return slot->point;
    int u=x*256-px,v=z*256-pz;
    int depth=(s16)((u*sn+v*cs)>>15),side=(s16)((u*cs-v*sn)>>15);
    if(depth<=0)depth=100;
    int screen=quot(side*256,depth);
    if(screen>32671)screen=32512;
    if(screen< -32768)screen=-32512;
    slot->key=id;
    slot->point=(Point){96+screen,depth,height(-py,depth),height(512-py,depth)};
    return slot->point;
}
static void project_one(volatile u16 *r,int id,int mask){
    int x=id>>8,z=id&255;
    int u=x*256+128-px,v=z*256+128-pz;
    int d=(s16)((u*sn+v*cs)>>15);
    if(d<=0)d=100;
    if(d>=288){
        int l=(d>>1)-(d>>3)+204;
        int s=(s16)((u*cs-v*sn)>>15);
        if(s>l || s< -l)return;
    }
    if(d>=512){
        if(!(mask&10)){
            if(v>160 && (mask&1))mask=1;
            if(v< -160 && (mask&4))mask=4;
        }else if(!(mask&5)){
            if(u>160 && (mask&8))mask=8;
            if(u< -160 && (mask&2))mask=2;
        }
    }
    int lo=191,hi=0;
    int active=mask|((mask<<1)&15)|(mask>>3);
    Point p[4];
    for(int k=0;k<4;k++)if(active&(1<<k))
        p[k]=vertex(x+(k==1||k==2),z+(k>=2));
    for(int k=0;k<4;k++)if(mask&(1<<k)){
        int a=p[k].x,b=p[(k+1)&3].x;
        if(a>=b){mask&=~(1<<k);continue;}
        lo=min(lo,a);hi=max(hi,b);
    }
    if(hi>=512 && lo< -512)return;
    r[3]=1;r[4]=d;r[5]=1;r[6]=0;r[7]=0xe3b4;
    for(int i=0;i<4;i++){
        volatile u16 *dst=r+8+4*i;
        if(active&(1<<i)){
            dst[0]=p[i].x;dst[1]=p[i].lo;dst[2]=p[i].hi;
            dst[3]=p[i].z|((mask&(1<<i))?0:0x8000);
        }else dst[3]=0xffff;
    }
    r[24]=id;r[25]=(max(lo,0)<<8)|min(hi,191);
}
static int project_world(volatile u16 *fb){
    volatile u16 *list=fb-4096,*table=fb+0x4000;
    int angle=fb[2]&1023;
    sn=sine[angle>>1];cs=sine[(angle>>1)+128];
    px=fb[3];py=(s16)fb[4];pz=fb[5];level=70+(s16)fb[6];
    for(int i=0;i<256;i++)corners[i].key=-1;
    for(int i=0;i<512;i++)table[i*32]=0xffff;
    int n=list[0];
    if(n>3066 || list[1]!=0x5047)n=0;
    for(int i=0;i<n/2;i+=3){
        int id=list[i+2],a=list[i+3],b=list[i+4];
        if((id>>8)>=80 || (id&255)>=50)continue;
        volatile u16 *r=table+(((id>>4)+id)&511)*32;
        r[0]=id;r[1]=a;r[2]=b;r[3]=0;
        int mask=((a>>8)!=129)|(((a&255)!=129)<<1)|(((b>>8)!=129)<<2)|(((b&255)!=129)<<3);
        project_one(r,id,mask);
    }
    list[0]=0;list[1]=0x5047;
    fb[0]=~fb[1];return 4;
}
