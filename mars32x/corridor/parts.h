/* Additional draw types. Doors are single flat quads. Props use the
 * source graphics and 8.8 nearest-neighbour scaling of the MD. */
typedef struct { Point a,b; int kind; } Face;
typedef struct { Face face; int depth,door; } Extra;
#define NEXTRA (COUNT(props)+COUNT(door_cells))
#if MD_RECORDS
#define POSITIONS actors
#else
#define POSITIONS props
#endif
/* In the G snapshot a slime attempts its move after projection. Contact
 * changes the yaw used by the near-clipped stripe, not the geometry.
 * This models the visual effect for this specific snapshot only. */
static inline int stripe_heading(Camera c){
    for(int i=0;i<COUNT(props);i++){
        const Prop *v=&POSITIONS[i];
        if(v->ground && (unsigned)(c.x-v->x+320)<=640 && (unsigned)(c.z-v->z+320)<=640)
            return (c.heading-4)&1023;
    }
    return c.heading;
}
static inline void billboard(Point p,int index){
    const Prop *v=&props[index];
    int w=p.lo,h=p.hi;
    int x0=p.x-w/2,y0=127-(p.z+h-h/2);
    int sx=quot(v->w*256,w),sy=quot(v->h*256,h);
    int x1=min(X1,x0+w),y1=min(H,y0+h+1);
    for(int y=max(0,y0);y<y1;y++){
        const u8 *row=art+v->offset+(((y-y0)*sy)>>8)*v->w;
        volatile u8 *dest=VIEW+y*PITCH;
        for(int x=max(X0,x0);x<x1;x++){
            u8 ink=row[((x-x0)*sx)>>8];
            if(ink)dest[x]=ink;
        }
    }
}
static inline void paint(Face *p){
    if(p->kind<2){
#if SPLIT
        if(p->a.z!=100 && p->b.z!=100 && (p->a.x>=X1 || p->b.x<X0))return;
#endif
        wall(p->a,p->b,p->kind);
    }
    else if(p->kind==2){
        Point a=p->a,b=p->b;
        quad(a.x,b.x,a.lo,a.hi,b.lo,b.hi,9);
    }else billboard(p->a,p->kind-3);
}
static int prepare(Camera cam,Extra *extra){
    Camera c=adjust(cam);
    int n=0;
    for(int j=0;j<COUNT(door_cells);j++){
        unsigned door=door_cells[j];
        int x=door&0x7f00,z=(door&255)<<8;
        int dz=(door>>15)*256,dx=256-dz;
        x+=dz/2;z+=dx/2;
        /* A close doorway can have two clamped corners at z=100 even
         * when the centre lies behind us. The MD still emits this sheet
         * for a cell in the current near octant. */
        if(((x+dx/2-c.x)*c.s+(z+dz/2-c.z)*c.c)<=0){
            int du=(x>>8)-(c.x>>8)+16,dv=(z>>8)-(c.z>>8)+16;
            int octant=1<<(((c.heading+64)&1023)>>7);
            if((unsigned)du>=33 || (unsigned)dv>=33 || !(near_mask[dv*33+du]&octant))continue;
        }
        Point a=project(c,x,z),b=project(c,x+dx,z+dz);
        if(b.z>=8192 || max(a.x,b.x)<0 || min(a.x,b.x)>=W)continue;
        extra[n++]=(Extra){{a,b,2},b.z,door};
    }
    for(int i=0;i<COUNT(props);i++){
        const Prop *v=&POSITIONS[i];
        if(!v->ground){
            int dx=(v->x>>8)-(c.x>>8)+16,dz=(v->z>>8)-(c.z>>8)+16;
            int octant=1<<(((c.heading+64)&1023)>>7);
            if((unsigned)dx>=33 || (unsigned)dz>=33 || !(near_mask[dz*33+dx]&octant))continue;
        }
        int u=v->x-c.x,w=v->z-c.z;
        int depth=(u*c.s+w*c.c)>>15;
        if(depth<128 || depth>=(v->ground?8192:4096))continue;
        int side=(u*c.c-w*c.s)>>15;
        int x=96+quot(side*256,depth);
        int width=quot(v->w*1024,depth),height=quot(v->h*1024,depth);
        if(v->ground && depth>=4096)height=max(4,height);
        /* A lone even column after clipping on the left has no complete
         * pair in the 39t04 centre loop. Its odd right-hand tail is skipped. */
        if(width<4 || height<4 || x-width/2>=W || x+width-width/2<=1)continue;
        int y=v->ground?69-quot(231*256,depth)+height/2:69+quot((v->y-231)*256,depth);
        if(y-height/2>=H || y+height-height/2<0)continue;
        int seen=0;
        /* E9B0 uses DBRA with the width itself. Retain the extra sample
         * within the depth strip, without an out-of-bounds read at W. */
        for(int k=max(0,x-width/2);k<min(W,x-width/2+width+1);k++)
            if(min(126,depth>>6)<cover[k]){seen=1;break;}
        if(!seen)continue;
        extra[n++]=(Extra){{{x,y,width,height},{0,0,0,0},3+i},depth,0};
    }
    for(int i=1;i<n;i++){
        Extra t=extra[i];
        int j=i;
        while(j>0 && extra[j-1].depth<t.depth){extra[j]=extra[j-1];j--;}
        extra[j]=t;
    }
    return n;
}
/* Merge in decreasing depth. Change the order of the adjacent jambs only.
 * A jamb on the camera side of the door must paint over it. */
static inline void jambs(int *q,int n,Extra *extra,Camera c){
    for(int i=0;i<n;i++){
        if(q[i]>=0)continue;
        int door=extra[~q[i]].door;
        if(!door)continue;
        int z_axis=door>>15;
        int cell=door&32767,step=z_axis?1:256;
        int first=z_axis?((cell&255)<<8):(cell&0x7f00);
        int eye=z_axis?c.z:c.x;
        int near=eye>first+256?cell+step:eye<first?cell-step:-1;
        for(int k=i-1;k>=0;k--){
            if(q[k]<0)continue;
            Packet *r=ordered[q[k]];
            if(r->depth>extra[~q[i]].depth+800)break;
            if(near==r->x*256+r->z){
                int tmp=q[k];
                for(int j=k;j<i;j++)q[j]=q[j+1];
                q[i--]=tmp;
                break;
            }
        }
        for(int k=i+1;k<n;k++){
            if(q[k]<0)continue;
            Packet *r=ordered[q[k]];
            if(r->depth+800<extra[~q[i]].depth)break;
            int id=r->x*256+r->z;
            if(id!=near && (id==cell+step || id==cell-step)){
                int tmp=q[k];
                for(int j=k;j>i;j--)q[j]=q[j-1];
                q[i++]=tmp;
            }
        }
    }
}
static inline int collect(Face *jobs,Camera c,int detailed){
    Extra extra[NEXTRA];
    int total=detailed?prepare(c,extra):0,k=0,n=0;
    int q[LIMIT+NEXTRA],size=0;
    for(int i=0;i<count;i++){
        Packet *r=ordered[i];
        if(!r->visible||r->depth>=8192)continue;
        while(k<total && extra[k].depth>=r->depth){q[size++]=~k;k++;}
        q[size++]=i;
    }
    while(k<total){q[size++]=~k;k++;}
    if(total)jambs(q,size,extra,adjust(c));
    for(int i=0;i<size;i++){
        if(q[i]<0){jobs[n++]=extra[~q[i]].face;continue;}
        Packet *r=ordered[q[i]];
        for(int j=0;j<4;j++)if(r->flags&(1<<j)){
            Point a=r->v[j],b=r->v[(j+1)&3];
            if(b.x>=0&&a.x<W){
                jobs[n].a=a;jobs[n].b=b;jobs[n++].kind=j&1;
            }
        }
    }
    return n;
}
