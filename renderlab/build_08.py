"""Private LAB08. Build from verified LAB07; no commercial data in Git."""
import hashlib,struct,sys
from pathlib import Path
import numpy as np
from build_lab import assemble,jump
from check_chairs import scaled

BASE=0x1ad000
TABLE=0x1b0000
END=0x3ffffe
HIGH=0x3b8000
def ukey(w,h,idx,par):
    return h*32+(idx-175)*4+par*2+(w&1)
def spans(col):
    dst=bytearray()
    last=0
    j=0
    while j<len(col):
        if not col[j]:
            j+=1
            continue
        i=j
        while j<len(col) and col[j]:
            j+=1
        pixels=col[i:j]
        masked=any(b<16 or not b&15 for b in pixels)
        dst+=bytes([i-last,(j-i)+(128 if masked else 0)])+pixels
        last=j
    dst.append(255)
    return bytes(dst)

def bake(r,top):
    # For any height there can be only two widths; the parity selects one.
    pairs=sorted({(32768//d,59392//d) for d in range(512,4097) if 32768//d<=top})
    data=bytearray()
    ptrs=bytearray(4*32*(max(h for w,h in pairs)+1))
    widths=bytearray(len(ptrs)//4)
    seen={}
    saved=0
    low=bytearray()
    for w,h in pairs:
        for i in range(175,183):
            pix=scaled(r,(i,32,58,w,h,0xf1fc))
            for par in (0,1):
                a=np.pad(pix,((0,0),(par,(w+par)&1)))
                b=((a[:,::2]<<4)|a[:,1::2]).T
                stream=b''.join(spans(c.tobytes()) for c in b)
                key=ukey(w,h,i,par)
                assert not widths[key]
                widths[key]=w
                if stream not in seen:
                    if HIGH+len(data)+len(stream)<=END-16384:
                        seen[stream]=HIGH+len(data)
                        data+=stream
                    else:
                        seen[stream]=0x1b2000+len(low)
                        low+=stream
                else:saved+=len(stream)
                struct.pack_into('>I',ptrs,key*4,seen[stream])
    print('full sizes',len(pairs),'angles x parity 16','index',len(ptrs),'data',len(data),'dedup',saved)
    assert len(ptrs)<=8192 and 0x1b2000+len(low)<=0x1d0000
    assert set(r[0x1b2000:0x1b2000+len(low)])=={255}
    r[0x1b2000:0x1b2000+len(low)]=low
    print('low bank payload',len(low))
    assert set(r[TABLE:TABLE+len(ptrs)])=={255}
    r[TABLE:TABLE+len(ptrs)]=ptrs
    assert set(r[0x1af000:0x1af000+len(widths)])=={255}
    r[0x1af000:0x1af000+len(widths)]=widths
    r[HIGH:HIGH+len(data)]=data
    print('first free',hex(HIGH+len(data)),'remaining',END-HIGH-len(data))
    return max(h for w,h in pairs)

prefix="""
entry:
 move.w 32(a0),d0
 subi.w #175,d0
 cmpi.w #7,d0
 bhi.w fallback
 cmpi.l #0x0020003a,18(a0)
 bne.w fallback
 cmpi.l #0xf1fc,78(a0)
 bne.w fallback
 tst.l 4(a4)
 bne.w fallback
 move.l 22(a0),d1
 cmp.l 8(a4),d1
 bne.w fallback
 move.w (a4),d2
 andi.w #1,d2
"""
draw="""
 /* a0 stream, d2 odd nibble. A3 points to the byte row at x=0. */
 lea 0xffff8b30,a3
 move.w 2(a4),d0
 lsl.w #2,d0
 suba.w d0,a3
 move.w (a4),d0
 andi.w #0xfffe,d0
 lea columns(pc),a1
 adda.w d0,a1
 move.w 8(a4),d7
 add.w d2,d7
 subq.w #1,d7
 lsr.w #1,d7
 lea 0xeb4a,a5
 moveq #0,d0
 moveq #0,d1
 moveq #0,d3
column:
 movea.l a3,a2
 adda.w (a1)+,a2
"""
tail="""
 dbra d7,column
 movea.l (sp)+,a0
 rts
fallback:
 jsr 0xe9dc
 jsr 0xea1c
 jmp 0xe824
columns:
 .word """+','.join(str(512*(i//4)+(i%4)) for i in range(96))+'\n'

def rom_code(hmax):
    return prefix+f"""
 cmpi.w #32,8(a4)
 bhi.w fallback
 cmpi.w #{hmax},d1
 bhi.w fallback
 move.w 8(a4),d3
 andi.w #1,d3
 lsl.w #5,d1
 lsl.w #2,d0
 add.w d0,d1
 add.w d2,d1
 add.w d2,d1
 add.w d3,d1
 lea 0x1af000,a1
 move.b 9(a4),d0
 cmp.b (a1,d1.w),d0
 bne.w fallback
 lsl.w #2,d1
 lea {TABLE},a1
 move.l (a1,d1.w),d0
 beq.w fallback
 move.l a0,-(sp)
 movea.l d0,a0
"""+draw+"""
more:
 moveq #0,d1
 move.b (a0)+,d1
 cmpi.b #255,d1
 beq.s done
 lsl.w #2,d1
 adda.w d1,a2
 move.b (a0)+,d3
 bmi.s blend
 neg.w d3
 lsl.w #2,d3
 lea opaque(pc),a6
 jmp (a6,d3.w)
blend:
 andi.w #127,d3
 subq.w #1,d3
mix:
 move.b (a0)+,d0
 move.b (a5,d0.w),d4
 and.b d4,(a2)
 or.b d0,(a2)
 addq.l #4,a2
 dbra d3,mix
 moveq #0,d3
 bra.s more
done:
"""+tail+"""
 .rept 123
 move.b (a0)+,(a2)
 addq.l #4,a2
 .endr
opaque:
 moveq #0,d3
 bra.w more
"""


# Two test-only slots in the extra floor records block. The test map has
# no campaign or SRAM. Do not copy this address into a campaign build.
ram_code=prefix+"""
 cmpi.w #32,8(a4)
 bhi.w fallback
 cmpi.w #58,d1
 bhi.w fallback
 /* Key is width, height, frame, X phase. */
 move.w 8(a4),d1
 lsl.w #8,d1
 or.w 10(a4),d1
 swap d1
 add.w d0,d0
 add.w d2,d0
 move.w d0,d1
 lea 0xffff1000,a1
 cmp.l (a1),d1
 beq.s first
 lea 1024(a1),a1
 cmp.l (a1),d1
 beq.s second
 /* Replace the less recently used entry, then synthesize the pairs
  * with the same X and Y maps as in the direct renderer. */
 tst.b 0xffff1800
 bne.s fill_first
 move.b #1,0xffff1800
 bra.s fill
fill_first:
 lea -1024(a1),a1
 clr.b 0xffff1800
 bra.s fill
first:
 clr.b 0xffff1800
 bra.w cached
second:
 move.b #1,0xffff1800
 bra.w cached
fill:
 move.l d1,(a1)
 movem.l d2/a1,-(sp)
 jsr 0xe9dc
 jsr 0xea1c
 movem.l (sp),d2/a1
 lea 4(a1),a6
 lea 0x24030c,a1
 move.w 32(a0),d0
 lsl.w #2,d0
 lea 0x8eef0,a5
 adda.l (a1,d0.w),a5
 move.w 8(a4),d7
 lea 0xffff428e,a3
 move.w #-1,d1
 move.w d1,d0
 add.w d7,d0
 add.w d0,d0
 move.w #-1,2(a3,d0.w)
 tst.w d2
 beq.s even
 move.w d1,-(a3)
 addq.w #1,d7
even:
 subq.w #1,d7
 lsr.w #1,d7
build_col:
 bsr.w source
 movea.l a1,a2
 move.w d2,d3
 bsr.w source
 eori.w #4,d2
 lea 0xffff418e,a4
 move.w 0xffff40b8,d5
 moveq #0,d6
build_pixel:
 add.w (a4)+,d6
 move.b (a2,d6.w),d0
 lsl.b d3,d0
 andi.b #240,d0
 move.b (a1,d6.w),d1
 lsr.b d2,d1
 andi.b #15,d1
 or.b d1,d0
 move.b d0,(a6)+
 dbra d5,build_pixel
 dbra d7,build_col
 lea 0xffff40ae,a4
 movem.l (sp)+,d2/a1
cached:
 move.l a0,-(sp)
 lea 4(a1),a0
"""+draw+"""
 move.w 10(a4),d5
copy:
 move.b (a0)+,d0
 beq.s skip
 move.b (a5,d0.w),d4
 and.b d4,(a2)
 or.b d0,(a2)
skip:
 addq.l #4,a2
 dbra d5,copy
"""+tail+"""
source:
 moveq #0,d2
 move.w (a3)+,d0
 bmi.s empty
 bclr #0,d0
 beq.s high
 moveq #4,d2
high:
 movea.l a5,a1
 lea 0xf1fc,a4
 adda.w (a4,d0.w),a1
 rts
empty:
 lea clear(pc),a1
 rts
clear:
 .space 64
"""


def visual(r):
    # This map uses the original 5F palette, where 2 and 3 are identical.
    # Select the existing black seam LUT instead of dark grey on dark grey.
    old=bytes((n-2)*2 for n in r[0xe4aa:0xe4aa+38])
    start=r.index(old,0x1ac000,0x1ad000)
    r[start:start+38]=bytes(0 if k==2 else k for k in old)
    # Plane B is a repeated 8x128 strip. Use spatial half tones, never
    # alternate frames or write to the other CRAM entries.
    asm=''
    for i,(plane,depth,tone) in enumerate([
        (512,12,0x11),(512,16,0x12),(512,20,0x22),(512,24,0x23),(512,28,0x33),
        (0,28,0x44),(0,24,0x55),(0,20,0x56),(0,16,0x66),(0,12,0x67)]):
        asm+=f"""
 move.w #{plane},d1
 move.w #{depth*256},d2
 jsr 0x4bea
 cmpi.w #128,d1
 ble.s 1f
 move.w #128,d1
1:
 move.l #{tone*0x01010101},d4
 bsr.w band
"""
    asm+="""
 move.w #128,d1
 move.l #0x77777777,d4
band:
 /* D6 starts at zero; a cut above the screen is skipped automatically. */
 btst #0,d6
 beq.s 2f
 rol.l #4,d4
2:
 cmp.w d1,d6
 bge.s 3f
 move.l d4,(a0)+
 rol.l #4,d4
 addq.w #1,d6
 bra.s 2b
3:
 rts
"""
    raw,_=assemble(0x1ae000,asm)
    assert len(raw)<4096 and set(r[0x1ae000:0x1ae000+len(raw)])=={255}
    r[0x1ae000:0x1ae000+len(raw)]=raw
    jump(r,0x184436,0x1ae000)
    print('visual code',len(raw))


def build(path,mode,out):
    r=bytearray(Path(path).read_bytes())
    assert hashlib.sha256(r).hexdigest()=='bb13928e4c45e2ec0bead7f827a4b192b72529daef6882c28dca0533eef462fb'
    assert mode in ('ram','rom','view','both')
    version=r.index(b'lab07')
    r[version:version+5]={'ram':b'l08ra','rom':b'l08ro','view':b'l08fx','both':b'lab08'}[mode]
    if mode!='view':
        raw,sym=assemble(BASE,ram_code if mode=='ram' else rom_code(bake(r,32)))
        print('code',len(raw),{k:hex(v) for k,v in sym.items() if k in ('cached','column','fallback','fill','entry')})
        assert set(r[BASE:BASE+len(raw)])=={255} and len(raw)<=4096
        r[BASE:BASE+len(raw)]=raw
        jump(r,0xe81c,BASE)
        r[0xe822:0xe824]=b'\x4e\x71'
    if mode in ('view','both'):
        visual(r)
    struct.pack_into('>H',r,398,sum(v for v, in struct.iter_unpack('>H',r[512:])) & 65535)
    print(out,hashlib.sha256(r).hexdigest())
    Path(out).write_bytes(r)

if __name__=='__main__':build(*sys.argv[1:])
