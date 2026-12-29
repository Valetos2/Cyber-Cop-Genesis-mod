/* Input on pad 1 is active-high A, B, C, Start and the four directions.
 * The test is explicitly confined to the three-cell-wide G corridor.
 * All angles are even table positions in a 1024-unit revolution. */
enum { UP=1, DOWN=2, LEFT=4, RIGHT=8, B=16, C=32, A=64, START=128 };
enum { FREE=1, TOUR=2, BENCH=3 };
enum { MASONRY=0, LIT=1, ALL=2 };
typedef struct {
    int x,z,yaw,previous,mode,layer,hidden,chord;
    unsigned clock,pause,shown;
} Pilot;
static inline void home(Pilot *p){
    p->x=7398;p->z=10006;p->yaw=246;p->mode=FREE;p->clock=0;p->pause=0;p->shown=0;
}
static inline void pilot(Pilot *p,unsigned pad){
    unsigned edge=pad&~p->previous;
    unsigned release=p->previous&~pad;
    p->previous=pad;
    if(pad&START){
        if(edge&START)p->chord=0;
        if(!p->chord && (pad&(A|B|C))){
            p->chord=1;
            if(pad&A){home(p);p->mode=BENCH;p->layer=ALL;}
            else if(pad&B)p->layer=p->layer==ALL?MASONRY:p->layer+1;
            else p->hidden=!p->hidden;
        }
    }else if(release&START){
        if(!p->chord)home(p);
    }else if(pad&(UP|DOWN|LEFT|RIGHT|A|C)){
        p->mode=FREE;
        int turn=(!!(pad&RIGHT)-!!(pad&LEFT))*4;
        p->yaw=(p->yaw+turn)&1023;
        int f=!!(pad&UP)-!!(pad&DOWN),r=!!(pad&C)-!!(pad&A);
        int s=sine[p->yaw/2],c=sine[p->yaw/2+128];
        int speed=(f&&r)?11:16;
        int dx=((s*f+c*r)*speed+16384)>>15,dz=((c*f-s*r)*speed+16384)>>15;
        p->x=clamp(p->x+dx,7398,14566);
        p->z=clamp(p->z+dz,9728,10495);
        Camera eye=adjust((Camera){p->x,p->z,s,c,p->yaw});
        p->x=eye.x;p->z=eye.z;
    }else if(edge&B){
        if(p->mode==FREE){home(p);p->mode=TOUR;}
        else p->mode=FREE;
    }
    if(p->mode==TOUR){
        int k=p->clock;
        p->shown=k;
        if(p->pause)p->pause--;
        else if(++p->clock>=1152)p->clock=0;
        p->z=10006;
        p->x=7398+16*(k<448?k:k<576?448:k<1024?1024-k:0);
        p->yaw=(246+4*(k<448?0:k<576?k-448:k<1024?128:k-896))&1023;
    }else if(p->mode==BENCH){
        p->shown=p->clock;
        p->x=7398+16*p->clock;p->z=10006;p->yaw=246;
        if(++p->clock==449)p->clock=0;
    }
}
