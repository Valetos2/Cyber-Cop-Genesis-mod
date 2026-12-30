/* Effects only. Poll the mono FIFO on the slave alongside the V-INT meter.
 * The bank is local to SDRAM. No SH-2 cartridge reads during the game. */
typedef unsigned short u16;
typedef unsigned char u8;
typedef struct {u16 offset,length;} Clip;
#define BANK ((const u8*)0x06005100)
#define IO(x) (*(volatile u16*)(0x20004000u+(x)))
typedef struct {
    int command,on,level,step,left,repeat,nbits,mono,mid,idx;
    unsigned bits;
    const u8 *ptr;
} Channel;
static Channel v={.command=0x3258};
static const int adjust[]={13,15,19,28};
static inline void select_clip(int id){
    const Clip *c=(const Clip *)BANK+id-36;
    v.ptr=BANK+c->offset;
    v.left=c->length;
    v.idx=id;
    v.repeat=v.level=v.nbits=v.bits=0;
    v.step=128;
}
int sound_step(void){
    int cmd=IO(0x22);
    if(!v.mid){
        /* Precharge both channels at exact digital zero. Do not mix the
           power-on value into the beginning of the first real effect. */
        IO(0x32)=1024;
        IO(0x30)=0x105;
        IO(0x38)=512;
        IO(0x38)=512;
        IO(0x38)=512;
        for(int i=0;i<512 && !(IO(0x38)&0x4000);i++){}
        IO(0x30)=0x100;
        v.mid=512;
    }
    if(cmd!=v.command){
        v.command=cmd;
        int id=cmd&255;
        if(id==56 && v.idx==55){v.left=0;v.idx=56;}
        if(id>=36 && id<=55 && id!=52)select_clip(id);
    }
    if(!v.left && !v.repeat && !v.idx)return 0;
    if(!v.on){
        int period=IO(0x2e)==50?1056:1066;
        v.mid=v.mono=1+period/2;
        IO(0x32)=period+1;
        IO(0x30)=0x105;
        IO(0x38)=v.mid;
        IO(0x38)=v.mid;
        IO(0x38)=v.mid;
        v.on=1;
    }
    if(IO(0x38)&0x8000)return 1;
    if(v.repeat){
        IO(0x38)=v.mono;
        v.repeat--;
        return 1;
    }
    if(!v.left && v.idx==55)select_clip(55);
    if(!v.left){
        IO(0x38)=v.mid;
        v.repeat=2;
        v.mono=v.mid;
        v.idx=0;
        return 1;
    }
    if(v.nbits<3){
        v.bits|=(unsigned)*v.ptr++<<v.nbits;
        v.nbits+=8;
    }
    unsigned code=v.bits&7;
    v.bits>>=3;
    v.nbits-=3;
    int a=code&3;
    int delta=(v.step*(2*a+1))>>2;
    v.level+=(code&4)?-delta:delta;
    int step=(v.step*adjust[a])>>4;
    v.step=step<8?8:step>12000?12000:step;
    int x=v.mid+(v.level>>6);
    v.mono=x<2?2:x>2*v.mid-3?2*v.mid-3:x;
    v.repeat=2;
    v.left--;
    IO(0x38)=v.mono;
    return 1;
}
