/* PAN Y=231, pitch=-1. Same near/far break as 38t28.
 * A near ceiling lamp cannot reach the first visible row in this mode. */
static inline void light_disk(int side,int depth,int floor){
    int height=floor?231:281;
    int radius=floor?128:64;
    int x=96+quot(side*256,depth);
    int w=quot(radius*256,depth);
    if(x+w<0 || x-w>=W)return;
    int y=69+quot((floor?-height:height)*256,depth);
    int h=max(1,quot(quot(height*radius*256,depth),depth-radius));
    for(int row=max(0,y-h);row<=min(127,y+h);row++){
        int dx=(disk[10*(h-1)+(row<y?y-row:row-y)]*w)>>8;
        span(x-dx,x+dx,row,floor?4:7);
    }
}
static inline void pool(int side,int depth){
    const int eye=231;
    int start=max(1,quot(eye*256,depth+128));
    for(int t=start;t<=69;t++){
        int d=eye*256-t*depth;
        if(d>128*t)continue;
        if(d< -128*t)break;
        int idx=quot((d<0?-d:d)*64+(t>>1),t);
        int scale=(9079*t+1024)>>11;
        int w=chord[idx]*scale;
        int x=6324224+side*64*scale;
        span((x-w)>>16,(x+w)>>16,69-t,4);
    }
}
static inline void illumination(Camera camera){
    Camera c=adjust(camera);
    int octant=1<<(((camera.heading+64)&1023)>>7);
    for(int i=0;i<COUNT(lights);i++){
        int x=lights[i]>>8,z=lights[i]&255;
        int dx=x-(c.x>>8)+16,dz=z-(c.z>>8)+16;
        if((unsigned)dx>=33 || (unsigned)dz>=33 || !(near_mask[dz*33+dx]&octant))continue;
        int u=(x<<8)+128-c.x,v=(z<<8)+128-c.z;
        int depth=(u*c.s+v*c.c)>>15;
        if(depth<72)continue;
        int side=(u*c.c-v*c.s)>>15;
        int limit=(depth>>1)+192;
        if(side>limit || side< -limit)continue;
        if(depth<=1152)pool(side,depth);
        else {light_disk(side,depth,0);light_disk(side,depth,1);}
    }
}
