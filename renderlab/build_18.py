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

    def corners(self):
        # $D354..$D450 only: the four vertical edges of the same height.
        # Full x and z keys. The sorter reuses this space AFTER projection.
        self.asm("""
clear18:
 movem.l d0-d2/a0-a1,-(sp)
 lea 0xffff0900,a0
 moveq #-1,d0
 .set slot,0
 .rept 64
 move.w d0,slot(a0)
 .set slot,slot+16
 .endr
| Compute rotation of (+/-128, +/-128) once per world, before rounding.
 move.w 0xffff260c,d2
 lea 0x11508,a0
 move.w (a0,d2.w),d0
 lea 256(a0),a0
 move.w (a0,d2.w),d1
 ext.l d0
 ext.l d1
 lsl.l #7,d0
 lsl.l #7,d1
 move.l d1,d2
 add.l d0,d1
 sub.l d0,d2
| d1=A=(cos+sin)*128, d2=B=(cos-sin)*128. Pairs are (Z,X).
 lea 0xffff0d20,a1
 movem.l d1-d2,(a1)
 move.l d1,-4(a1)
 move.l d2,8(a1)
 neg.l d1
 neg.l d2
 movem.l d1-d2,-16(a1)
 move.l d2,-8(a1)
 move.l d1,12(a1)
 movem.l (sp)+,d0-d2/a0-a1
 jmp 0x2f45e4
ll18: moveq #0,d5
 bra.s corner18
lr18: moveq #8,d5
 bra.s corner18
ur18: moveq #16,d5
 bra.s corner18
ul18: moveq #24,d5
corner18:
 move.w 8(a0),d2
 move.w 12(a0),d3
 move.w d2,d4
 lsr.w #6,d4
 add.b 12(a0),d4
 andi.w #63,d4
 lsl.w #4,d4
 lea 0xffff0900,a4
 adda.w d4,a4
 cmp.w (a4),d2
 bne.s new18
 cmp.w 2(a4),d3
 bne.s new18
 movem.w 4(a4),d0-d1/d6-d7
| $183082 always clears N, even if projected Y is negative.
 moveq #0,d4
 rts
new18:
 move.w d2,(a4)
 move.w d3,2(a4)
 lea 0xffff0d00,a3
 movem.l (a3),d0/d2
 add.l 16(a3,d5.w),d0
 add.l 20(a3,d5.w),d2
 add.l d0,d0
 add.l d2,d2
 swap d0
 swap d2
 lea 0xffff261a,a3
 jsr 0xf7722
 add.w 0xffff0f1a,d1
 add.w 0xffff0f1a,d6
 movem.w d0-d1/d6-d7,4(a4)
 moveq #0,d4
 rts
""")
        self.link(0x3b7c,'clear18')
        for p,name in zip((0xd36e,0xd3ac,0xd3f2,0xd432),('ll18','lr18','ur18','ul18')):
            assert self.src[p:p+6].hex()=='4eb900004c86'
            self.link(p,name,True)

    def frustum(self):
        # Centre transform in exactly the same 8.8 coordinates as $F2D38.
        # For PAN a corner must satisfy |X| <= 3Z/8 to enter the viewport.
        # A half cell projects onto either plane by at most
        # 128*sqrt(2)*sqrt(1+(3/8)^2) < 194. Keep 204 plus a near guard.
        self.asm("""
filter18:
 move.w 8(a0),d2
 sub.w 0xffff2622,d2
 addi.w #128,d2
 move.w 12(a0),d0
 sub.w 0xffff2626,d0
 addi.w #128,d0
 move.w d0,d1
 move.w d2,d3
 move.w 0xffff260c,d4
 lea 0x11508,a1
 move.w (a1,d4.w),d5
 muls.w d5,d1
 muls.w d5,d3
 lea 256(a1),a1
 move.w (a1,d4.w),d5
 muls.w d5,d0
 muls.w d5,d2
 add.l d3,d0
 sub.l d1,d2
 movem.l d0/d2,0xffff0d00
 add.l d0,d0
 swap d0
 tst.w d0
 bgt.s 1f
 moveq #100,d0
1: move.w d0,0xffff0d08
 cmpi.w #288,d0
 blt.s accept18
 btst #0,0xffff0f01
 bne.s accept18
 add.l d2,d2
 swap d2
 tst.w d2
 bpl.s 1f
 neg.w d2
1:
 move.w d0,d1
 lsr.w #1,d0
 lsr.w #3,d1
 sub.w d1,d0
 addi.w #204,d0
 cmp.w d0,d2
 bhi.s reject18
accept18:
 movea.l 0xffff5724,a1
 jmp 0xcf08
reject18:
 rts
""")
        self.link(0xf323c,'filter18')
        # $F2D38 returned the same depth in D7, clearing N.
        self.r[0xcf38:0xcf3e]=bytes.fromhex('3e39ffff0d08')

def build(src,dst,variants=()):
    r=Path(src).read_bytes()
    a=Update(r)
    a.options()
    a.seam()
    if '--visual-reference' not in variants:
        a.sort()
        a.corners()
        a.frustum()
    assert a.r[a.pc:END]==fill(a.pc,END)
    assert a.r[0x200000:0x220000]==r[0x200000:0x220000]
    a.word(398,sum(t for t, in struct.iter_unpack('>H',a.r[512:]))&65535)
    print(hex(a.pc),END-a.pc,a.r[398:400].hex(),hashlib.sha256(a.r).hexdigest())
    Path(dst).write_bytes(a.r)
    return a

if __name__=='__main__':build(sys.argv[1],sys.argv[2],sys.argv[3:])
