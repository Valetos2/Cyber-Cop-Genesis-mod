"""40t06. Assemble the resident PWM bank from the owner's isolated FX."""
from pathlib import Path
import os,struct,subprocess,tempfile
import numpy as np
from build import l,w,word,ptr,sha
from assets import AGENTS,TILES
from packing import compress,unpack_stream
from fx45_03 import alternate,entry
from sound_03 import compile_player,convert,encode,sources

IDS=(*range(36,52),53,54,55)
APPROVED=(36,42,43,45,54)
LOW=(37,38,39,49,51)
A,B=0x5100,0x33890
RING=0xefc0
BANK=0x3f7100
LOADER=0x3f4efc
DMA=0x2445fa+72

def previous(src,i):
    raw,n,d=entry(src[BANK:],i-36,True)
    # 40t04/05 use lossless runs after sample 8192 for 45.
    return (raw[:3935] if i==45 else raw),n,d

def render(src,waves,i,n):
    if i==55:
        # Keep the original loop period. Extend both ends periodically
        # so the sinc window never sees an artificial edge.
        wave=np.frombuffer(src[0x1f9200:0x1f92c0],'i1').astype(float)*60.
        return convert(np.tile(wave,3),len(wave),n,21600*len(wave)/n,21600)
    wave=np.frombuffer(waves[i],'<i2')[::2].astype(float)
    start=max(0,int(np.flatnonzero(abs(wave)>15)[0])-90)
    signal=convert(wave,start,n,44100,21600)
    return signal*np.minimum(1.,np.arange(n,0,-1)*44100/21600/1100)

def banks(src,folder):
    waves=sources(folder)
    a,b=bytearray(20*8),bytearray()
    clips={}
    for i in IDS:
        raw,n,d=previous(src,i)
        orig=d
        if i not in APPROVED:
            n,d=n*d,1
            raw=encode(render(src,waves,i,n))
        base,data=(A,a) if i in LOW else (B,b)
        address=0x06000000+base+len(data)
        assert 0<n<65536 and 1<=d<=3
        struct.pack_into('>IHH',a,(i-36)*8,address,n,d-1)
        data+=raw
        data+=bytes(-len(data)%4)
        clips[i]=dict(address=address,samples=n,rate=21600//d,previous=21600//orig,
                      length=len(raw),sha256=sha(raw),retained=i in APPROVED)
    # Leave all renderer BSS (including sprite cache), queues and stacks alone.
    assert A+len(a)<=RING and B+len(b)<=0x3e000
    return bytes(a),bytes(b),clips

def graphics(src):
    # Full DMA transfers only. The size words and the maps stay in place.
    return [(TILES,w(src,TILES-2)),*((p+2,w(src,p)) for p in AGENTS),(0x2aa392,0x2c40)]


def keep_frame(r):
    # item03 rebuilds the upper seven lines of the Russian shop label
    # directly from these five tiles, outside the ordinary DMA path.
    border=0x51428-5*32
    lookup=l(r,0x3ef898)
    indices={w(r,lookup+2*i)&0x7ff for i in range(12)}
    assert lookup==0x519ac and indices==set(range(0x104,0x109))
    assert l(r,0x3ef8ac)==TILES-40*32
    p=TILES+(0x104-40)*32
    tiledata=r[p:p+160]
    r[0x3ef8ac:0x3ef8b0]=ptr(border-0x104*32)
    return border,tiledata

def repack(r):
    border,frame=keep_frame(r)
    old=l(r,0x3ef0aa)
    assert old==0x244e78 and l(r,old+64)==0
    table=r[old:old+64]
    spaces=[]
    for p,n in graphics(r):
        orig=r[p:p+n]
        packed=compress(orig)
        assert len(packed)<n and orig==unpack_stream(packed)
        r[p:p+len(packed)]=packed
        table+=ptr(p)+ptr(p)
        spaces.append(((p+len(packed)+3)&~3,(p+n)&~3))
    assert spaces[0][0]<=border and spaces[0][1]==border+len(frame)
    spaces[0]=(spaces[0][0],border)
    r[border:0x51428]=frame
    table+=ptr(0)
    assert DMA+len(table)<=0x244740
    r[DMA:DMA+len(table)]=table
    r[0x3ef0aa:0x3ef0ae]=ptr(DMA)
    return spaces

def distribute(r,spaces,portions):
    parts=[]
    it=iter(spaces)
    pos,end=next(it)
    for dest,data in portions:
        while data:
            if pos==end:pos,end=next(it)
            size=min(end-pos,len(data))
            assert size>0 and (pos|dest|size)&3==0
            r[pos:pos+size]=data[:size]
            parts.append((pos,dest,size))
            pos+=size
            data=data[size:]
            dest+=size
    return parts

BOOT="""
    .text
    mov r1,r0
    and #4,r0
    tst r0,r0
    bt done
    mova segments,r0
    mov r0,r4
next:
    mov.l @r4+,r5
    tst r5,r5
    bt done
    mov.l @r4+,r6
    mov.l @r4+,r7
copy:
    mov.l @r5+,r0
    mov.l r0,@r6
    dt r7
    bf/s copy
    add #4,r6
    bra next
    nop
done:
    mov.l r2,@r1
    mov #13,r0
    shll2 r0
    shll2 r0
    ldc r0,sr
    rts
    nop
    .balign 4
segments:
"""

def bootstrap(r,parts):
    # Slave copies through uncached aliases before replying S32X.
    # Master, reset and cold startup share the same ready() epilogue.
    pre=os.environ.get('SH2_PREFIX','sh-elf-')
    asm=BOOT+''.join(f'    .long {0x22000000+p},{0x26000000+dst},{size//4}\n'
                     for p,dst,size in parts)+'    .long 0\n'
    with tempfile.TemporaryDirectory() as d:
        (Path(d)/'copy.s').write_text(asm,encoding='ascii')
        subprocess.run([pre+'as','--big','--isa=sh2','-o','copy.o','copy.s'],check=True,cwd=d)
        subprocess.run([pre+'objcopy','-O','binary','copy.o','copy.bin'],check=True,cwd=d)
        code=(Path(d)/'copy.bin').read_bytes()
    # The 39t05 sound_step slot has been disconnected since 40t03.
    assert len(code)<=0x290 and ptr(0x06002efc) not in r
    r[LOADER:LOADER+len(code)]=code
    assert r[0x3f2282:0x3f2290].hex()=='2122e00d40084008400e000b0009'
    r[0x3f2282:0x3f2290]=bytes.fromhex('d001402b0009')+ptr(0x06002efc)+word(9)*2
    # The gate runs from the 32X boot page. Release the cartridge bus
    # before clearing COMM, restore RV after *both* replies as before.
    assert r[0x342:0x348].hex()=='700021400028' and r[0x37e:0x382]==bytes(4)
    r[0x344:0x382]=bytes.fromhex('11400007')+r[0x344:0x37e]
    return len(code)

def player_source():
    src=alternate()
    for old,new in [
        ('if(id==56 && v.idx==55){v.left=0;v.idx=56;}','if(id==56){v.left=v.repeat=0;v.idx=56;}'),
        ('typedef struct {u16 offset,length;} Clip;', 'typedef struct {const u8 *ptr; u16 length,hold;} Clip;'),
        ('v.ptr=BANK+(c->offset&~7);','v.ptr=c->ptr;'),
        ('v.hold=c->offset&7;', 'v.hold=c->hold;')]:
        assert src.count(old)==1
        src=src.replace(old,new)
    return src

def player():
    return compile_player(player_source())

def install(r,folder):
    assert (l(r,0x3dc),l(r,0x3f2374),l(r,0x3f2304))==(0xddf8,0x2600e000,0x06004d54)
    a,b,clips=banks(bytes(r),folder)
    spaces=repack(r)
    parts=distribute(r,spaces,[(0xe000,a[0x8f00:]),(B,b)])
    size=bootstrap(r,parts)
    addr,code=player()
    assert len(code)<=0x3f0
    r[0x3f2304:0x3f2308]=ptr(addr)
    r[0x3f6d10:BANK]=code.ljust(0x3f0,b'\0')
    r[BANK:]=a[:0x8f00]
    r[0x3dc:0x3e0]=ptr(0xe000)
    r[0x3f2374:0x3f2378]=ptr(0x26000000+RING)
    return dict(player=len(code),entry=addr,loader=size,parts=parts,clips=clips,
                sizes=[len(a),len(b)],available=sum(q-p for p,q in spaces),
                audio_sha=sha(a+b))
