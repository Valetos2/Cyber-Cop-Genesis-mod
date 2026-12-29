/* Compact, hand-set 5 by 7 capitals for the instrument panel. */
static const u8 letters[][7]={
 {14,17,19,21,25,17,14},{4,12,4,4,4,4,14},{14,17,1,6,8,16,31},
 {30,1,1,14,1,1,30},{2,6,10,18,31,2,2},{31,16,16,30,1,1,30},
 {14,16,16,30,17,17,14},{31,1,2,4,8,8,8},{14,17,17,14,17,17,14},{14,17,17,15,1,1,14},
 {14,17,17,31,17,17,17},{30,17,17,30,17,17,30},{15,16,16,16,16,16,15},
 {30,17,17,17,17,17,30},{31,16,16,30,16,16,31},{31,16,16,30,16,16,16},
 {15,16,16,23,17,17,15},{17,17,17,31,17,17,17},{14,4,4,4,4,4,14},
 {7,2,2,2,2,18,12},{17,18,20,24,20,18,17},{16,16,16,16,16,16,31},
 {17,27,21,21,17,17,17},{17,25,21,21,19,17,17},{14,17,17,17,17,17,14},
 {30,17,17,30,16,16,16},{14,17,17,17,21,18,13},{30,17,17,30,20,18,17},
 {15,16,16,14,1,1,30},{31,4,4,4,4,4,4},{17,17,17,17,17,17,14},
 {17,17,17,17,17,10,4},{17,17,17,21,21,27,17},{17,17,10,4,10,17,17},
 {17,17,10,4,4,4,4},{31,1,2,4,8,16,31},
 {0,0,0,31,0,0,0},{1,1,2,4,8,16,16},{0,4,4,31,4,4,0}
};
enum { BG=16, INK, SOFT, DIM, EDGE, MINT, OCHRE, PANE, SEA, NIGHT, PALE };
#define RGB(r,g,b) (0x8000|(r)|((g)<<5)|((b)<<10))
static const u16 colors[]={
    RGB(1,2,4),RGB(29,31,31),RGB(15,20,23),RGB(5,8,11),RGB(7,12,15),
    RGB(7,29,25),RGB(31,20,6),RGB(2,4,6),RGB(2,14,14),RGB(0,1,2),RGB(19,29,29)
};
static void box(int x,int y,int w,int h,int color){
    for(int j=0;j<h;j++){
        volatile u8 *p=SCREEN+PITCH*(y+j)+x;
        for(int k=0;k<w;k++)p[k]=color;
    }
}
static void glyph(int x,int y,int ch,int scale,int color){
    if(ch==' ')return;
    int pos=ch>='A'?ch-'A'+10:ch>='0'?ch-'0':ch=='-'?36:ch=='/'?37:38;
    for(int i=0;i<7;i++){
        unsigned row=letters[pos][i];
        for(int k=0;k<5;k++)if(row&(16>>k)){
            volatile u8 *p=SCREEN+(y+i*scale)*PITCH+x+k*scale;
            *p=color;
            if(scale==2){p[1]=color;p[PITCH]=color;p[PITCH+1]=color;}
        }
    }
}
static void label(int x,int y,const char *s,int scale,int color){
    while(*s){glyph(x,y,*s++,scale,color);x+=scale*6;}
}
static void number(int x,int y,int v,int digits,int scale,int color){
    while(digits--){
        int q=quot(v,10);
        glyph(x+digits*scale*6,y,'0'+v-10*q,scale,color);
        v=q;
    }
}
static void panel(void){
    for(int i=0;i<3;i++)
        for(int j=0;j<14;j++)box(13+6*i+(13-j)/3,10+j,4,1,i==0?SEA:MINT);
    label(41,10,"CYBER",2,INK);
    label(101,10,"-COP",2,MINT);
    box(161,9,1,16,DIM);
    label(174,14,"G / R32",1,PALE);
    label(287,16,"FPS",1,SOFT);
    box(14,32,292,1,DIM);
    label(14,39,"MAP",1,SOFT);
    label(269,39,"MODE",1,SOFT);
    box(62,46,196,1,EDGE);box(62,177,196,1,EDGE);
    box(62,47,1,130,EDGE);box(257,47,1,130,EDGE);
    for(int k=0;k<4;k++){
        int x=(k&1)?257:62,y=(k&2)?177:46;
        box(x-(k&1?7:0),y,8,1,MINT);
        box(x,y-(k&2?7:0),1,8,MINT);
    }
    label(269,76,"YAW",1,SOFT);
    label(269,114,"DRAWS",1,SOFT);
    label(269,153,"LAYER",1,SOFT);
    for(int j=0;j<3;j++)box(269,67+j*38,36,1,DIM);
    label(14,184,"32X",1,OCHRE);label(38,184,"03",1,SOFT);
    label(268,184,DUAL?"2 SH2":"1 SH2",1,SOFT);
    box(14,198,292,1,DIM);
    label(15,206,"PAD",1,MINT);label(39,206,"MOVE/TURN",1,SOFT);
    label(106,206,"A/C",1,MINT);label(130,206,"SLIDE",1,SOFT);
    label(173,206,"B",1,MINT);label(185,206,"TOUR",1,SOFT);
    label(222,206,"START",1,MINT);label(258,206,"RESET",1,SOFT);
}
static void map_view(Camera c){
    for(int u=0;u<31;u++){
        int x=57-u;
        for(int v=0;v<9;v++){
            int z=43-v;
            int color=cells[z*80+x]?EDGE:PANE;
            u32 paint=color*0x01010101u;
            volatile u32 *p=(volatile u32 *)(SCREEN+(50+4*u)*PITCH+16+4*v);
            p[0]=paint;p[80]=paint;p[160]=paint;p[240]=paint;
        }
    }
    for(int j=0;j<COUNT(door_cells);j++){
        int door=door_cells[j],x=(door>>8)&127,z=door&255;
        if(x>=27&&x<=57&&z>=35&&z<=43)box(16+(43-z)*4,50+(57-x)*4,4,4,OCHRE);
    }
    for(int j=0;j<COUNT(lights);j++){
        int z=lights[j]&255,x=lights[j]>>8;
        if(x>=27&&x<=57&&z>=35&&z<=43)box(17+(43-z)*4,51+(57-x)*4,2,2,SEA);
    }
    int x=16+((44*256-1-c.z)>>6),y=50+((58*256-1-c.x)>>6);
    for(int i=1;i<=9;i++){
        int px=x-((i*c.c+16384)>>15),py=y-((i*c.s+16384)>>15);
        if(py>=50&&py<174)box(px,py,1,1,MINT);
    }
    box(x-2,y-2,5,5,MINT);box(x-1,y-1,3,3,NIGHT);box(x,y,1,1,INK);
}
typedef struct { int panel,fps,yaw,mode,layer,draws; } Last;
static Last panels[2];
static int interval,completed,rate,hz;
static int hidden_palette;
static void stats_reset(void){
    interval=-1;completed=0;rate=0;hz=0;hidden_palette=0;
    for(int i=0;i<2;i++)panels[i].panel=0;
}
static inline void set_trim(int hidden){
    if(hidden==hidden_palette)return;
    for(int k=0;k<COUNT(colors);k++)CRAM[BG+k]=hidden?colors[0]:colors[k];
    hidden_palette=hidden;
}
static void stats(Frame *f){
    int tick=COMM[1];
    if(interval<0 && f->serial>=3){
        interval=tick;
        hz=(VDP&0x8000)?60:50;
    }else if(interval>=0){
        completed++;
        int elapsed=(tick-interval)&65535;
        if(elapsed>=hz){
            rate=clamp(quot(hz*completed+elapsed/2,elapsed),0,hz);
            interval=tick;completed=0;
        }
    }
    Last *d=&panels[FS&1];
    /* The HUD owns CRAM 16 and above. Blank just that palette at VBlank.
     * Each bank keeps its border when hidden and refreshes the numbers on return. */
    if(f->hidden && d->panel)return;
    if(!d->panel){
        panel();
        d->fps=d->yaw=d->mode=d->draws=d->layer=-1;
        d->panel=1;
    }
    if(d->fps!=rate){
        box(257,10,24,14,BG);
        if(rate)number(257,10,rate,2,2,rate>=hz-1?MINT:OCHRE);
        else label(257,10,"--",2,DIM);
        d->fps=rate;
    }
    if(d->mode!=f->mode){
        box(269,51,36,9,BG);
        label(269,52,f->mode==TOUR?"TOUR":f->mode==BENCH?"TEST":"FREE",1,MINT);
        d->mode=f->mode;
    }
    if(d->yaw!=f->c.heading){
        box(269,89,36,14,BG);
        number(269,89,(f->c.heading*360+512)>>10,3,2,INK);
        d->yaw=f->c.heading;
    }
    if(d->draws!=f->faces){
        box(269,127,36,14,BG);
        number(269,127,f->faces,3,2,INK);
        d->draws=f->faces;
    }
    if(d->layer!=f->layer){
        box(269,166,36,7,BG);
        label(269,166,f->layer==MASONRY?"WALLS":f->layer==LIT?"LIGHT":"SCENE",1,OCHRE);
        d->layer=f->layer;
    }
    map_view(f->c);
    int pos=quot((f->c.x-7398)*191,7168);
    box(64,186,pos+1,3,SEA);box(65+pos,186,191-pos,3,DIM);
    box(64+pos,186,1,3,INK);
}
