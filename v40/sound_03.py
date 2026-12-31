"""40t03 PWM. Process isolated effects only. No music, no live recording."""
from pathlib import Path
import os, struct, subprocess, tempfile
import numpy as np
from build import HERE,sha,w,l,ptr,word

# At 21.6 kHz, hold each sample for 1..6 periods. The clips with the
# strongest upper spectrum get the smallest divisors within 0x8f00 bytes.
DIV=(1,3,2,2,4,3,1,1,2,6,3,4,5,3,3,5,0,4,3,2)
CAPTURE='3f4c0d76f4692faa43cf3fa66e7d77109ee1ff829837d6db387eea187f5eb2e5'
ORIGINAL='bd1ac164dc57766f5c37c5cf905bf34bd3bc489bc164da20dec6e009619c4501'

def player_source():
    # Keep the 39t05 decoder, V-INT ABI, stop command and loop handling.
    src=(HERE.parent/'mars32x/game/pwm.c').read_text(encoding='ascii')
    assert src.count('    if(!v.mid){')==1 and src.count('        int period=')==1
    src=src[:src.index('    if(!v.mid){')]+src[src.index('    if(cmd!=v.command)'):]
    src=src.replace('mono,mid,idx;','mono,mid,idx,hold,start;')
    src=src.replace('v.ptr=BANK+c->offset;', '''v.ptr=BANK+(c->offset&~7);
    v.hold=c->offset&7;''')
    src=src.replace('        int period=', '''        /* No PWM writes at boot. Prime on first request with neutral
         * samples at exact digital zero. Bound the empty wait and
         * keep the mixer muted through the remainder of this video tick. */
        if(!v.mid){
            IO(0x32)=1024;
            IO(0x30)=0x105;
            IO(0x38)=512;
            IO(0x38)=512;
            IO(0x38)=512;
            for(int i=0;i<512 && !(IO(0x38)&0x4000);i++){}
            IO(0x30)=0x100;
            v.mid=512;
            v.start=IO(0x2a);
            return 0;
        }
        if(v.start==IO(0x2a))return 0;
        int period=''')
    src=src.replace('    v.repeat=2;\n    v.left--;','    v.repeat=v.hold;\n    v.left--;')
    assert src.count('v.hold')==2
    return src

def compile_player(source=None,limit=0x06005100):
    pre=os.environ.get('SH2_PREFIX','sh-elf-')
    flags=('-m2 -mb -ffreestanding -fno-builtin -fno-common -fno-stack-protector '
           '-fomit-frame-pointer -fno-unwind-tables -fwrapv -Os -Wall -Wextra -Werror '
           '-ffixed-r1 -ffixed-r3 -ffixed-r8').split()
    with tempfile.TemporaryDirectory() as d:
        def run(tool,*args):
            return subprocess.check_output([pre+tool,*args],text=True,cwd=d)
        (Path(d)/'pwm_03.c').write_text(source if source is not None else player_source(),encoding='ascii')
        run('gcc',*flags,'-c','pwm_03.c','-o','pwm.o')
        lib=run('gcc','-m2','-mb','-print-libgcc-file-name').strip()
        (Path(d)/'pwm.ld').write_text("""OUTPUT_FORMAT("elf32-sh")
SECTIONS {
 . = 0x06004d10;
 .text : { *(.text*) }
 .rodata ALIGN(4) : { *(.rodata*) }
 .data ALIGN(4) : { *(.data*) }
 .bss : { *(.bss*) *(COMMON) }
 ASSERT(SIZEOF(.bss)==0, "Uninitialized audio state")
 ASSERT(.<=0x06005100, "PWM overlaps bank")
 /DISCARD/ : { *(.comment*) *(.note*) *(.eh_frame*) }
}""".replace("0x06005100",f"0x{limit:08x}"))
        run('ld','-T','pwm.ld','-o','snd','pwm.o',lib)
        run('objcopy','-O','binary','snd','snd.bin')
        entry=next(int(s.split()[0],16) for s in run('nm','snd').splitlines() if s.endswith(' _sound_step'))
        return entry,(Path(d)/'snd.bin').read_bytes()

def convert(wave,start,n,hz,rate):
    # Symmetric, normalized, band-limited fractional delay filter.
    # Do not widen the spectrum of the two lower-rate PCM sources.
    x=np.arange(n)*hz/rate+start
    t=np.arange(-80,81)
    center=np.rint(x).astype('int64')
    offset=x[:,None]-center[:,None]-t
    limit=0.88*min(1.0,rate/hz)
    window=np.where(abs(offset)<80,.42+.5*np.cos(offset*np.pi/80)+.08*np.cos(offset*np.pi/40),0.)
    kernel=np.sinc(offset*limit)*window
    y=np.pad(wave,82)[82+center[:,None]+t]
    return np.sum(y*kernel,axis=1)/np.sum(kernel,axis=1)

def encode(wave):
    # Same 3-bit adaptive delta code as effects05. Select the nearest
    # reconstruction level, then pack from the least significant bit.
    raw=bytearray()
    acc=bits=level=0
    step=128
    for target in np.rint(wave).astype('int32').tolist():
        err=target-level
        a=min(3,2*abs(err)//step)
        delta=(step*(a*2+1))>>2
        level+=-delta if err<0 else delta
        step=max(8,min(12000,step*(13,15,19,28)[a]>>4))
        acc|=(a|(4 if err<0 else 0))<<bits
        bits+=3
        if bits>=8:
            raw.append(acc&255)
            acc>>=8
            bits-=8
    if bits:raw.append(acc)
    return raw

def sources(folder):
    waves={i:(folder/('fx%d.pcm'%i)).read_bytes() for i in [0,*range(36,52),53]}
    assert sha(b''.join(waves.values()))==CAPTURE and not any(waves[0])
    return waves

def bank(cart,folder):
    waves=sources(folder)
    old=cart[0x3f7100:0x3ffaf0]
    assert sha(old)==ORIGINAL
    blob=bytearray(80)
    for j,d in enumerate(DIV):
        if not d:continue
        i=j+36
        n=round(w(old,j*4+2)*3/d)
        if i>=54:
            start,count,hz=(0x1f9000,494,6595) if i==54 else (0x1f9200,192,9766)
            wave=np.frombuffer(cart[start:start+count],'i1').astype(float)*60.
            data=convert(wave,0,n,hz,21600/d)
        else:
            wave=np.frombuffer(waves[i],'<i2')[::2].astype(float)
            start=max(0,int(np.flatnonzero(abs(wave)>15)[0])-90)
            data=convert(wave,start,n,44100,21600/d)
            data*=np.minimum(1.,np.arange(n,0,-1)*44100*d/21600/1100)
        blob+=bytes(-len(blob)%8)
        struct.pack_into('>HH',blob,j*4,len(blob)+d-1,n)
        blob+=encode(data)
    blob+=bytes(-len(blob)%4)
    assert len(blob)<=0x8f00,len(blob)
    return blob

def install(result,folder):
    assert l(result,0x3f2304)==0x06002efc and l(result,0x3dc)==0xdaf0
    assert result[0x3f6d40:0x3f7100]==word(0x511f)*480
    entry,code=compile_player()
    data=bank(result,folder)
    assert len(code)<=0x3f0
    result[0x3f2304:0x3f2308]=ptr(entry)
    result[0x3f6d10:0x3f7100]=code.ljust(0x3f0,b'\0')
    result[0x3f7100:0x400000]=data+word(0x511f)*((0x8f00-len(data))//2)
    result[0x3dc:0x3e0]=ptr(0x5100+len(data))
    return dict(player=len(code),bank=len(data),entry=entry,divisors=DIV,sha256=sha(data))
