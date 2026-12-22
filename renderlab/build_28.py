"""Genesis 38t28. Increment from a user's verified 38t27 cartridge."""
import hashlib
import math
from pathlib import Path
import struct
import sys
from build_27 import Update as Earlier
from build_10 import END, fill

BASE='31ac7b2563fb194479e5ef63115ee832f3b95a61bf5a69754c50617e9fc69262'
START=0x3db15c
LAST=1152
CHORDS=0x3d5210

class Update(Earlier):
    def __init__(self,data):
        assert hashlib.sha256(data).hexdigest()==BASE
        assert data[START:END]==fill(START,END)
        self.src=data
        self.r=bytearray(data)
        self.pc=START
        self.symbols={}
        self.r[0x1f98ce:0x1f98d3]=b'38t28'

    def pools28(self):
        # Reuse the rejected 38t27 width tables. Q6 world half-chords
        # of a disk of radius 128, independent of camera or distance.
        assert self.src[0xd4a0:0xd4a6].hex()=='4ef9003dac10'
        assert self.src[0xcfc8:0xcfce].hex()=='4ef9001f1d78'
        for i in range(8193):
            self.word(CHORDS+2*i,round(math.sqrt(8192**2-i*i)))
        factors=CHORDS+2*8193
        for p in range(-70,59):
            self.word(factors+2*(p+70),round(64*math.hypot(256,p)))
        assert factors+258<=0x3dac10
        self.asm(f"""
lamps28:
 tst.b 0xffff0856
 bne.w skip28
 movea.l 0xffff5338,a1
 cmpa.l #0xffff5724,a1
 bhs.w skip28
 moveq #7,d1
 btst #6,d0
 beq.s 1f
 moveq #9,d1
1: move.w d1,-(sp)
 move.w d1,(a1)+
 move.w #512,d0
 move.w #64,d1
 jsr 0xd022
 bmi.s 2f
 move.l a1,0xffff5338
2: cmpi.w #7,(sp)+
 bne.w skip28
| A clipped ceiling does not consume a record. The original code
| could publish its unused slot when the disk survived clipping.
 movea.l 0xffff5338,a1
 cmpa.l #0xffff5724,a1
 bhs.w skip28
 move.w #4,(a1)+
 clr.w 10(a0)
 move.w #128,0xffff2234
 jsr 0x4c04
 bmi.w skip28
 cmpi.w #{LAST},d7
 bhi.s far28
 cmpi.w #128,d7
 blo.s skip28
| Recover X before division, including the signed DIVS remainder.
 move.l d0,d3
 swap d3
 ext.l d3
 subi.w #96,d0
 muls.w d7,d0
 add.l d3,d0
 asr.l #8,d0
 move.w d0,(a1)+
 bpl.s 3f
 neg.w d0
3: move.w d7,d3
 lsr.w #1,d3
 addi.w #192,d3
 cmp.w d3,d0
 bhi.s skip28
 move.w d7,(a1)+
 move.w 0xffff2624,(a1)+
 move.w #-1,(a1)+
 bra.s add28
far28:
 jsr 0xd040
 bmi.s skip28
add28:
 move.l a1,0xffff5338
skip28:
 rts

pools28:
 cmpi.w #4,(a0)
 bne.s 1f
 cmpi.w #-1,8(a0)
 beq.s 2f
1: jmp 0x1f1cf0
2: movem.l d0-d7/a1-a3,-(sp)
 moveq #0,d2
 move.w 6(a0),d2
 cmpi.w #48,d2
 blo.w end28
 cmpi.w #512,d2
 bhi.w end28
 move.w 0xffff0f1a,d3
 addi.w #70,d3
 ble.w end28
 cmpi.w #128,d3
 bhi.w end28
| PAN is an offset horizon. In TILT invert pitch.py on the
| floor. For t = 70 + pitch - y, the row's depth is
| Zrow = H*(65536+p*p-p*t)/(256*t), p=0 in PAN.
| D = A - B*t = 256*t*(Zrow-Zcentre). Step D by subtraction.
 moveq #0,d4
 btst #0,0xffff0f01
 beq.s 3f
 move.w d3,d4
 subi.w #70,d4
3: move.w d4,d6
 muls.w d6,d6
 mulu.w d2,d6
 move.l d2,d1
 swap d1
 add.l d1,d6
 move.w d4,d5
 muls.w d2,d5
 moveq #0,d1
 move.w 4(a0),d1
 lsl.l #8,d1
 add.l d1,d5
| First candidate at the far tangent. A rounded-down divisor
| can give ceil(t), never beyond it for visible rows.
 move.l d5,d0
 addi.l #32768,d0
 lsr.l #4,d0
 move.l d6,d7
 lsr.l #4,d7
 divu.w d0,d7
 andi.l #65535,d7
 bne.s 4f
 moveq #1,d7
4: cmp.w d3,d7
 bhi.w end28
| Horizontal factor per row (Q21): 256 / (H * hypot(256,p)).
 addi.w #70,d4
 add.w d4,d4
 lea {factors},a2
 mulu.w (a2,d4.w),d2
 addi.l #128,d2
 lsr.l #8,d2
 move.w d2,d0
 lsr.w #1,d0
 addi.l #134217728,d0
 divu.w d2,d0
 andi.l #65535,d0
 movea.l d0,a3
 mulu.w d7,d0
 movea.l d0,a1
 lea {CHORDS},a2
 move.l d5,d1
 swap d1
 mulu.w d7,d1
 swap d1
 move.w d5,d0
 mulu.w d7,d0
 add.l d1,d0
 sub.l d0,d6
row28:
 move.l d6,d0
 bpl.s 5f
 neg.l d0
5: add.l d7,d0
 add.l d7,d0
 lsr.l #2,d0
 divu.w d7,d0
 cmpi.w #8192,d0
 bhi.s outside28
 add.w d0,d0
 move.w (a2,d0.w),d2
 move.l a1,d3
 addi.l #1024,d3
 lsr.l #8,d3
 lsr.l #3,d3
 mulu.w d3,d2
 move.w 2(a0),d0
 muls.w d3,d0
 asl.l #6,d0
 addi.l #6324224,d0
 move.l d0,d4
 sub.l d2,d0
 add.l d4,d2
 swap d0
 swap d2
 moveq #70,d1
 add.w 0xffff0f1a,d1
 sub.w d7,d1
 jsr 0xe074
 bra.s advance28
outside28:
 tst.l d6
 bmi.s end28
advance28:
 sub.l d5,d6
 adda.l a3,a1
 addq.w #1,d7
 moveq #70,d0
 add.w 0xffff0f1a,d0
 cmp.w d0,d7
 bls.w row28
end28:
 movem.l (sp)+,d0-d7/a1-a3
 rts
""")
        self.link(0xcfc8,'lamps28')
        self.link(0xd4a0,'pools28')

    def install(self,logo=False):
        self.pools28()
        if logo:self.code(0x6bc,0x6c2,'jmp 0x3bca00')

def build(src,dst,logo=False):
    a=Update(Path(src).read_bytes())
    a.install(logo)
    assert a.r[a.pc:END]==fill(a.pc,END)
    assert a.r[0x200000:0x220000]==a.src[0x200000:0x220000]
    a.word(398,sum(t for t, in struct.iter_unpack('>H',a.r[512:]))&65535)
    print(hex(a.pc),END-a.pc,a.r[398:400].hex(),hashlib.sha256(a.r).hexdigest())
    Path(dst).write_bytes(a.r)
    return a
if __name__=='__main__':build(*sys.argv[1:3],logo="--logo" in sys.argv)
