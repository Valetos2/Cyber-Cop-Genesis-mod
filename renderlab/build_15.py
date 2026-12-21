"""38t15 / 68000. Private input: verified 38t14 (ordinary campaigns)."""
from pathlib import Path
import hashlib
import struct
import sys
from build_14 import Patch
from build_10 import END, fill, longs, put
from visibility import lists
from live_14 import blockers

BASE='0d9702a8119c744490ee129b5e1254a8457264871734c86f9fbec700b84e2a5e'
START=0x2f50fe


class Update(Patch):
    def __init__(self,data):
        assert hashlib.sha256(data).hexdigest()==BASE
        assert data[START:END]==fill(START,END)
        self.r=bytearray(data)
        self.pc=START
        self.symbols={}
        self.r[0x1f98ce:0x1f98d3]=b'38t15'

    def slider(self):
        # $119 is temporarily remapped for painting; $22C is the original ID.
        # The old overlay guard skipped 4..9 only; ID 15 is on that page too.
        self.asm("""
overlay15:
 cmpi.w #15,d0
 beq.s skip
 cmpi.w #4,d0
 blt.s regular
 jmp 0x183ad8
regular: jmp 0x183ae0
skip: jmp 0x183b00
""")
        self.link(0x183ad0,'overlay15')
        # Don't change cheat 15 into the lamps row when unplugging a mouse.
        self.asm("""
removed15:
 cmpi.b #15,0xffff0119
 beq.s stay
 cmpi.b #10,0xffff0119
 bcs.s stay
 jmp 0x1f29de
stay: jmp 0x1f2a24
""")
        self.link(0x1f29d2,'removed15')

    def white(self):
        # Reference only, not part of the default ROM. Use wall-stripe index
        # 7 in both parity tables. Leave transparency, effects and HUD intact.
        for table in range(10):
            shift=(table&1)*4
            offset=0x1ac404+256*table
            for b in range(256):
                n=(b>>shift)&15
                if 2<=n<=7:
                    self.r[offset+b]=b^((n^7)<<shift)

    def controls(self):
        # $F10.b now means TILT when nonzero. Zero on cold boot is PAN.
        self.word(0x1ab018,0x6604)   # front mode label: BNE -> tilt
        self.word(0x2d7d9a,0x6608)   # level entry: BNE -> leave mode=3
        self.word(0x1ab186,0x4e71)  # persist the actual projection bit
        for p in (0x1ab0c0,0x1ab0e6,0x1a10d2):
            assert self.r[p:p+2]==b'\x18\x00'
            self.word(p,0x2000)
        self.asm("""
range_front:
 move.w 0xffff0f12,d0
 bsr.s index15
 lea digits_front(pc),a5
 adda.w d0,a5
 jmp 0x1ab056
range_sleep:
 move.w 0xffff0f0c,d0
 bsr.s index15
 lea digits_sleep(pc),a0
 adda.w d0,a0
 jmp 0x2d7f6e
index15:
 lsr.w #8,d0
 subi.w #16,d0
 cmpi.w #16,d0
 bls.s 1f
 moveq #4,d0
1: andi.w #28,d0
 rts
digits_front:
 .ascii "16  20  24  28  32  "
digits_sleep:
 .byte 28,33,255,0,29,27,255,0,29,31,255,0,29,35,255,0,30,29,255,0
""")
        self.link(0x1ab036,'range_front')
        self.link(0x2d7f56,'range_sleep')

    def after_blast(self):
        # Lab cache becomes stale permanently, but live V1 remains valid.
        # Only the test room ever reaches this invalidation stub.
        self.link_to(0x1a4006,0x1f44ae)
        for k,size in ((0x1a10c0,8),(0x1a1160,8),(0x1ab194,6)):
            self.r[k:k+size]=b'\x4e\x71'*(size//2)
        self.link_to(0x1ab19a,0x1ab0b0)
        self.asm("""
cached_near:
 tst.b 0xffff0f08
 bne.s 1f
 jmp 0x1a401c
1: jmp 0x2f4432
cached_far:
 tst.b 0xffff0f08
 bne.s 1f
 cmpi.w #0x1800,0xffff0f0c
 bhi.s 1f
 jmp 0x1a502a
1: jmp 0x2f4494
""")
        self.link(0x2f442c,'cached_near')
        self.link(0x2f448e,'cached_far')

    def link_to(self,p,dest):
        struct.pack_into('>HI',self.r,p,0x4ef9,dest)

    def farther(self):
        # Extend only with the difference 24->28 and 28->32. A sector
        # covers 8 possible yaw indices. Retain the nearest-first R24 pass.
        trig=struct.unpack_from('>640h',self.r,0x11508)
        orders=list(lists(self.r))
        groups=[[] for _ in range(128)]
        for sector in range(64):
            seen=set(orders[((sector+4)&63)>>3])
            # Read back the base R24 stream instead of assuming it is dense.
            p=longs(self.r,0x2edd9e+4*(72+sector),1)[0]
            while self.r[p:p+2]!=b'\x7f\xff':
                key,packed=struct.unpack_from('>hH',self.r,p)
                z=((packed+128)&255)-128
                seen.add((key+80*z,z))
                p+=4
            rays=[(trig[i],trig[i+128]) for i in range(8*sector,8*sector+8)]
            for z in range(-37,38):
                for x in range(-37,38):
                    if not 196<=x*x+z*z<=37**2 or (x,z) in seen:continue
                    nearest=33*32768
                    for a,b in rays:
                        xy=x*a+z*b
                        m=abs(a)+abs(b)
                        if abs(x*b-z*a)*256<=98*xy+385*m:
                            nearest=min(nearest,xy-(m+1)//2)
                    if nearest<32*32768:
                        groups[sector+64*(nearest>=28*32768)].append((x,z))
        # One shared barrier row per occupied signed offset; the second
        # and third offsets repeat the first if the slice has <3 cells.
        # Only read inside the map once destination bounds have passed.
        keys=sorted(set().union(*groups))
        slices={}
        for x,z in keys:
            g=blockers(x,z)
            assert len(g)==2
            slices[x,z]=tuple(d for row in g for d in (row+(row[0],)*(3-len(row))))
        patterns=sorted(set(slices.values()))
        ix={p:12*i for i,p in enumerate(patterns)}
        assert len(patterns)*12<32768
        cuts=self.add(b''.join(struct.pack('>6h',*p) for p in patterns))
        table=[]
        for points in groups:
            buf=bytearray()
            for x,z in sorted(points,key=lambda p:p[0]**2+p[1]**2):
                buf+=struct.pack('>hHH',x-80*z,(x*256+z)&65535,ix[slices[x,z]])
            table.append(self.add(buf+b'\x7f\xff'))
        tab=self.add(struct.pack('>128I',*table))
        self.asm(f"""
.equ reach,0xffff0f0c
far15:
 cmpi.w #0x1800,reach
 blo.s base20
 addi.w #256,d0
base20:
 moveq #1,d5
 jsr 0x2f451a
 cmpi.w #0x1c00,reach
 blo.s leave15
 bsr.s sector15
 cmpi.w #0x2000,reach
 bne.s leave15
 bsr.s sector32
leave15:
 jmp 0x2f44e2
sector15:
 lea {tab},a1
 bra.s delta15
sector32:
 lea {tab+256},a1
delta15:
 move.w 0xffff260c,d0
 lsr.w #2,d0
 andi.w #252,d0
 movea.l (a1,d0.w),a1
 lea {cuts},a6
 moveq #-127,d7
more15:
 move.w (a1)+,d0
 cmpi.w #0x7fff,d0
 beq.w done15
 move.w (a1)+,d1
 move.w (a1)+,d2
 cmp.b (a2,d0.w),d7
 bne.s more15
 add.w d4,d1
 cmpi.b #50,d1
 bhs.s more15
 cmpi.w #0x5000,d1
 bhs.s more15
 btst #1,0xffff0f01
 beq.s add15
 lea (a6,d2.w),a5
 move.w (a5)+,d3
 cmp.b (a2,d3.w),d7
 bne.s second15
 move.w 0(a5),d3
 cmp.b (a2,d3.w),d7
 bne.s second15
 move.w 2(a5),d3
 cmp.b (a2,d3.w),d7
 beq.s more15
second15:
 move.w 4(a5),d3
 cmp.b (a2,d3.w),d7
 bne.s add15
 move.w 6(a5),d3
 cmp.b (a2,d3.w),d7
 bne.s add15
 move.w 8(a5),d3
 cmp.b (a2,d3.w),d7
 beq.s more15
add15:
 cmpi.l #0xffff6bc8,0xffff5724
 bhs.s done15
 cmpi.l #0xffff51e8,0xffff4fd4
 bhs.s done15
 lea (a2,d0.w),a3
 move.w d1,d0
 andi.w #0xff00,d0
 move.w d0,8(a0)
 lsl.w #8,d1
 move.w d1,12(a0)
 movem.l d4/d7/a0-a2/a6,-(sp)
 jsr 0xcf02
 movem.l (sp)+,d4/d7/a0-a2/a6
 bra.w more15
done15: rts
""")
        self.link(0x2f44d0,'far15')

    def sentinel(self):
        # The 120th 44-byte record is legal. The optional empty marker
        # *after* it is not: 6BC8 is the next dynamic-object pointer.
        self.asm("""
end_record:
 cmpa.l #0xffff6bc8,a1
 beq.s 1f
 clr.w 2(a1)
1: rts
""")
        for p in (0xb87e,0xcefa,0xcf6a):
            assert self.r[p:p+8]==bytes.fromhex('337c000000024e75')
            self.link(p,'end_record')

def build(source,out,white=False):
    a=Update(Path(source).read_bytes())
    a.slider()
    if white:a.white()
    a.controls()
    a.after_blast()
    a.farther()
    a.sentinel()
    assert a.r[a.pc:END]==fill(a.pc,END)
    assert a.r[0x200000:0x220000]==Path(source).read_bytes()[0x200000:0x220000]
    a.word(398,sum(t for t, in struct.iter_unpack('>H',a.r[512:]))&65535)
    print(hex(a.pc),END-a.pc,a.r[398:400].hex(),hashlib.sha256(a.r).hexdigest())
    Path(out).write_bytes(a.r)


if __name__=='__main__':build(sys.argv[1],sys.argv[2],'--white' in sys.argv[3:])
