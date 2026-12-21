"""38t21: make the horizontal stripe readable through the selected wall range."""
from pathlib import Path
import hashlib,struct,sys
from build_20 import Update as Parent, LOOKUP, TAIL
from build_10 import END,fill

BASE='9c41d784f866bc76224aaf908a1ada46ff14c120451705636b62e70ec89be942'
# A run of duplicate dither masks after the last pattern used by 38t20.
START=0x1e2000

class Update(Parent):
    def __init__(self,data):
        assert hashlib.sha256(data).hexdigest()==BASE
        assert data[TAIL:END]==fill(TAIL,END)
        assert set(data[START:START+0x900])=={0x22}
        self.src=data
        self.r=bytearray(data)
        self.pc=START
        self.symbols={}
        self.r[0x1f98ce:0x1f98d3]=b'38t21'

    def stripe(self):
        # Keep the last clearly contrasting band. Distant 5F walls
        # have no colour between $444 and $888. Mission has $666 at 4.
        for ramp in (1,2):
            for depth in range(36,256):
                p=LOOKUP+512*ramp+2*depth
                assert self.r[p]==(0x83 if ramp==1 else 0x82)
                self.r[p]=0x84

        # Beyond depth 16 the wall body is entirely indices 1/2
        # (or 2 in special vision). Don't stamp alternating vertical
        # seams over the horizontal band on 1- or 2-pixel-wide faces.
        for table in (0x1ac604,0x1ac404):
            lut=bytearray(self.src[table:table+512])
            for i in range(512):
                if (i>>(4 if i>=256 else 0))&15 in (3,4):
                    lut[i]=i&255
            self.add(lut)
        # The old stripe interpolated a second time from two already
        # truncated Y coordinates. At 16..32 that creates single-pixel teeth.
        # 16 bins/cell. Cap at 32 so the 32-unit stripe spans >= 1 row.
        reciprocal=self.add(b''.join(struct.pack('>H',round(0x1000000/min(8192,d+8)))
                                      for d in range(0xe00,0x2200,16)))
        assert self.src[0xf0352:0xf0358].hex()=='4ef9002f49f4'
        assert self.src[0x1ac120:0x1ac126].hex()=='4ef9003a8b20'
        assert self.src[0xf03ba:0xf03c0].hex()=='1e3270005247'
        self.asm(f"""
seam21:
 cmpi.b #16,0xffff0f27
 blo.s original
 tst.b 0xffff0108
 bne.s original
 lea {START},a4
 cmpi.w #0x222,0xffff284e
 beq.s ready
 lea {START+512},a4
ready:
 jmp 0x1ac140
original:
 jmp 0x3a8b20

| Solid fill or alternate vision uses the legacy colour table.
| Starting at 14, an index-3 stripe can equal the index-2 wall.
solid21:
 move.b (a2,d7.w),d7
 addq.w #1,d7
 cmpi.w #3,d7
 bne.s done
 move.w d0,-(sp)
 move.w 0xffff2850,d0
 cmp.w 0xffff2852,d0
 bne.s 1f
 addq.w #1,d7
1: move.w (sp)+,d0
done:
 jmp 0xf03c0

| Same pre-tilt Y convention as $F0352. In PAN both rows are inclusive.
| $F878C/$F8798 saved the original adjacent endpoint depths before fill.
height21:
 cmpi.w #0x1000,d7
 blo.w near
 cmpi.w #0x2100,d7
 bhs.w near
 move.w 0xffff012a,d1
 subi.w #0x0e00,d1
 cmpi.w #0x1400,d1
 bhs.w near
 lea {reciprocal-0xe00//8},a2
 move.w #192,d0
 sub.w 0xffff0f38,d0
 move.w d7,d2
""" + ''.join(f"""
 lsr.w #3,d2
 andi.w #-2,d2
 move.w (a2,d2.w),d3
 move.w d0,d2
 muls.w d3,d2
 swap d2
 add.w 0xffff0f1e,d2
 move.w d2,{k+2}(a1)
 move.w d0,d2
 subi.w #32,d2
 muls.w d3,d2
 swap d2
 add.w 0xffff0f1e,d2
 move.w d2,{k+10}(a1)
""" + (' move.w 0xffff012a,d2\n' if not k else '') for k in (0,4)) + """
 jmp 0xf03a6
near:
 jmp 0x2f49f4
""")
        assert self.pc<=START+0x900
        self.link(0xf0352,'height21')
        self.link(0x1ac120,'seam21')
        self.link(0xf03ba,'solid21')

def build(src,dst):
    orig=Path(src).read_bytes()
    a=Update(orig)
    a.stripe()
    assert a.r[0x200000:]==orig[0x200000:]
    a.word(398,sum(t for t, in struct.iter_unpack('>H',a.r[512:]))&65535)
    print(hex(a.pc),END-TAIL,a.r[398:400].hex(),hashlib.sha256(a.r).hexdigest())
    Path(dst).write_bytes(a.r)
    return a

if __name__=='__main__':build(*sys.argv[1:3])
