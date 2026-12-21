"""38t18: build from a private standard 38t17. GNU m68k binutils."""
from pathlib import Path
import struct,hashlib,sys
from build_17 import Update as Parent
from build_10 import END,fill

BASE='b2a10acb912626f3f06fac1c2616f97344dcad7fd5308d6f0e7d6c28ffe198b3'
START=0x3a8a9e

class Update(Parent):
    def __init__(self,data):
        assert hashlib.sha256(data).hexdigest()==BASE
        assert data[START:END]==fill(START,END)
        self.src=data
        self.r=bytearray(data)
        self.pc=START
        self.symbols={}
        self.r[0x1f98ce:0x1f98d3]=b'38t18'

    def options(self):
        # Both menus share this routine. Preserve physical D-pad directions.
        self.word(0x1ab0ca,0x2000)
        self.word(0x1ab0e6,0x1000)
        self.asm("""
sleep18:
 move.w d1,d0
 moveq #0,d4
 btst #1,0xffff01af
 beq.s 1f
 moveq #4,d4
1: jsr 0x1ab172
 jmp 0x1ab206

| Front Options has a pad highlight, not a pointer. Only accept the
| mouse for the highlighted range. Preserve the pad edge and priority.
front18:
 move.w 0xffff0006,d4
 move.w d0,d1
 not.w d1
 and.w d1,d4
 move.w 0xffff0e9c,d1
 not.w d1
 move.w 0xffff018c,0xffff0e9c
 tst.w d4
 bne.s done18
 cmpi.w #7,0xffff4416
 bne.s done18
 tst.w 0xffff0200
 beq.s done18
 tst.b 0xffff0192
 beq.s done18
 and.w 0xffff018c,d1
 andi.w #3,d1
 beq.s done18
 andi.w #0xfffc,0xffff0190
 moveq #8,d4
 btst #1,d1
 beq.s done18
 moveq #4,d4
done18:
 tst.w d4
 jmp 0x185b80
""")
        self.link(0x1ab1fe,'sleep18')
        self.link(0x185b74,'front18')

    def seam(self):
        # The isolated 17D mock-up borrowed sprite colour 15. Use the
        # world-only slot 1 instead, without affecting vision palettes.
        for table in (0x10b8c,0x22850c):
            for p in struct.unpack_from('>16I',self.src,table):
                assert self.src[p+2:p+4]==b'\x00\x0e'
                self.word(p+2,0x222)
        for t in (2,3):
            shift=(t&1)*4
            offset=0x1ac404+t*256
            for b in range(256):
                n=b>>shift&15
                self.r[offset+b]=b^((n^1)<<shift) if 2<=n<=7 else b
        self.asm("""
seam18:
 lea 0x1ac604,a4
 cmpi.w #0x222,0xffff284e
 beq.s 1f
 lea 0x1ac404,a4
1: jmp 0x1ac140
""")
        self.link(0x1ac120,'seam18')

    def sort(self):
        # The world list is usually near-first. Moving the entire prefix
        # on each far insert costs more than drawing some whole faces.
        # 64 bins, up to 144 nodes, signed full-word compare even at extremes.
        self.asm("""
sort18:
 movem.l d0-d5/a0-a6,-(sp)
 lea 0xffff4fd8,a4
 movea.l 0xffff4fd4,a5
 move.l a5,d0
 sub.l a4,d0
 cmpi.l #56,d0
 bcs.w fallback
 cmpi.l #576,d0
 bhi.w fallback
 lea 0xffff0900,a6
 movea.l a6,a2
 moveq #0,d0
 .rept 32
 move.l d0,(a2)+
 .endr
 move.w #128,d4
| Read from the last item; insert BEFORE ties, keeping original order.
item:
 movea.l -(a5),a3
 move.w (a3),d2
 moveq #0,d0
 tst.w d2
 bmi.s bin
 move.b (a3),d0
 addq.w #1,d0
 cmpi.w #63,d0
 bls.s exact
 moveq #63,d0
exact:
 add.w d0,d0
bin:
 lea (a6,d0.w),a0
chain:
 move.w (a0),d1
 beq.s link
 cmp.w 2(a6,d1.w),d2
 bge.s link
 lea (a6,d1.w),a0
 bra.s chain
link:
 move.w d4,(a0)
 move.w d1,(a2)+
 move.w d2,(a2)+
 move.l a3,(a2)+
 addq.w #8,d4
 cmpa.l a4,a5
 bhi.s item
 lea 128(a6),a0
 moveq #63,d5
bucket:
 move.w -(a0),d0
 beq.s advance
emit:
 move.l 4(a6,d0.w),(a4)+
 move.w (a6,d0.w),d0
 bne.s emit
advance:
 dbra d5,bucket
 movem.l (sp)+,d0-d5/a0-a6
 rts
fallback:
 movem.l (sp)+,d0-d5/a0-a6
 jmp 0xf2cba
""")
        self.link(0x3eb0,'sort18')

def build(src,dst,variants=()):
    r=Path(src).read_bytes()
    a=Update(r)
    a.options()
    a.seam()
    a.sort()
    assert a.r[a.pc:END]==fill(a.pc,END)
    assert a.r[0x200000:0x220000]==r[0x200000:0x220000]
    a.word(398,sum(t for t, in struct.iter_unpack('>H',a.r[512:]))&65535)
    print(hex(a.pc),END-a.pc,a.r[398:400].hex(),hashlib.sha256(a.r).hexdigest())
    Path(dst).write_bytes(a.r)
    return a

if __name__=='__main__':build(sys.argv[1],sys.argv[2],sys.argv[3:])
