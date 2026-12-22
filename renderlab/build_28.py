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
SPAN=0x3da9a8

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
        for p in range(-100,101):
            self.word(factors+2*(p+100),round(64*math.hypot(256,p)))
        # At camera height 511 a unit on the ceiling can cover 35 px.
        # Sample the final half unit in two finer intervals (Q11/Q15).
        edge=factors+402
        tip=edge+2050
        for base,denom in ((edge,2048),(tip,32768)):
            for i in range(1025):
                gap=i/denom
                self.word(base+2*i,round(128*math.sqrt(gap*(128-gap))))
        offsets=tip+2050
        # The previous pool table also has room for column offsets
        # and a local rasterizer. Avoid changing the general span path.
        assert offsets+192*8==SPAN
        for x in range(192):
            self.word(offsets+x*8,(x>>3)*512)
        pc=self.pc
        self.pc=SPAN
        middle=''.join(f' move.l d1,-{512*i}(a5)\n' for i in range(22,0,-1))
        self.asm(f"""
span28:
| D0 <= D2, D1 already within the window. Keep D5-7 and A0-4.
 cmpi.w #191,d0
 bgt.w empty28
 tst.w d2
 bmi.w empty28
 tst.w d0
 bpl.s 1f
 moveq #0,d0
1: cmpi.w #191,d2
 ble.s 2f
 move.w #191,d2
2: lea 0x6348.w,a5
 add.w d1,d1
 add.w d1,d1
 movea.l (a5,d1.w),a5
 tst.w 0xffff2690
 bmi.s 3f
 move.l (a4),d1
 bra.s 4f
3: eori.w #28,d1
 andi.w #28,d1
 move.l (a4,d1.w),d1
4: lea 0x3bca26,a6
 lsl.w #3,d0
 lsl.w #3,d2
 move.l (a6,d0.w),d3
 move.l 4(a6,d2.w),d4
 lea {offsets},a6
 move.w (a6,d0.w),d0
 move.w (a6,d2.w),d2
 lea (a5,d0.w),a6
 adda.w d2,a5
 sub.w d2,d0
 bne.s 5f
 or.l d3,d4
 bra.s lastWord28
5: move.l (a6),d2
 eor.l d1,d2
 and.l d3,d2
 eor.l d1,d2
 move.l d2,(a6)
| One four-byte instruction per full 8-pixel column between
| end masks. For adjacent columns the jump goes to lastWord28.
 asr.w #7,d0
 jmp lastWord28+4(pc,d0.w)
{middle}
lastWord28:
 move.l (a5),d2
 eor.l d1,d2
 and.l d4,d2
 eor.l d1,d2
 move.l d2,(a5)
empty28:
 rts
""")
        assert self.pc<=0x3dac10 and self.symbols['span28']==SPAN
        self.pc=pc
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
 move.w #512,10(a0)
 move.w #64,0xffff2234
 addi.w #128,8(a0)
 addi.w #128,12(a0)
 jsr 0x4c04
 move.w (sp)+,d4
 tst.w d7
 ble.w skip28
 cmpi.w #{LAST},d7
 bhi.w far28
 cmpi.w #72,d7
 blo.w skip28
| One rotation for both disks. DIVS leaves the signed remainder
| in the upper half of D2. D0 contains only the low word of D2.
 move.l d2,d3
 swap d3
 ext.l d3
 subi.w #96,d0
 muls.w d7,d0
 add.l d3,d0
 asr.l #8,d0
 move.w d0,d2
 bpl.s 2f
 neg.w d2
2: move.w d7,d3
 lsr.w #1,d3
 addi.w #192,d3
 cmp.w d3,d2
 bhi.w skip28
| Ten bytes per record as before: color, X, Z, distance to plane, tag.
| In the last free slot prioritize the surface on the visible side.
 move.w 0xffff2624,d1
 cmpi.w #58,0xffff0f1a
 bge.s floor28
 move.w #512,d2
 sub.w d1,d2
 ble.s floor28
 move.w d4,(a1)+
 move.w d0,(a1)+
 move.w d7,(a1)+
 move.w d2,(a1)+
 move.w #-1,(a1)+
floor28:
 cmpi.w #7,d4
 bne.s add28
 cmpa.l #0xffff5724,a1
 bhs.s add28
 cmpi.w #-70,0xffff0f1a
 ble.s add28
 clr.w 10(a0)
 move.w #128,0xffff2234
 move.w #4,(a1)+
 move.w d0,(a1)+
 move.w d7,(a1)+
 move.w d1,(a1)+
 move.w #-1,(a1)+
 bra.s add28
far28:
 move.w d4,(a1)+
 jsr 0xd040
 bmi.s 3f
 move.l a1,0xffff5338
3: cmpi.w #7,d4
 bne.s skip28
| Discard an unused slot after clipping the upper disk.
 movea.l 0xffff5338,a1
 cmpa.l #0xffff5724,a1
 bhs.s skip28
 move.w #4,(a1)+
 clr.w 10(a0)
 move.w #128,0xffff2234
 jsr 0x4c04
 bmi.s skip28
 jsr 0xd040
 bmi.s skip28
add28:
 move.l a1,0xffff5338
skip28:
 rts

pools28:
 cmpi.w #-1,8(a0)
 beq.s 2f
 jmp 0x1f1cf0
2: movem.l d0-d7/a1-a3/a5-a6,-(sp)
 moveq #0,d2
 move.w 6(a0),d2
 beq.w end28
 cmpi.w #512,d2
 bhi.w end28
 move.w 0xffff0f1a,d4
 cmpi.w #-100,d4
 blt.w end28
 cmpi.w #100,d4
 bgt.w end28
 moveq #70,d3
 cmpi.w #4,(a0)
 beq.s 3f
 neg.w d4
 moveq #57,d3
3: add.w d4,d3
 ble.w end28
| PAN has an offset horizon. In TILT invert pitch.py on either
| plane. For floor t = 70 + pitch - y, ceiling t = y - 70 - pitch.
| Zrow = H*(65536+p*p-p*t)/(256*t), with p=0 in PAN, otherwise
| p=pitch on the floor, -pitch on the ceiling. H is always positive.
| D = A - B*t = 256*t*(Zrow-Zcentre). Step D by subtraction.
 btst #0,0xffff0f01
 bne.s 4f
 moveq #0,d4
4: move.w d4,d6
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
| First candidate at the far tangent. Eliminate invisible
| disks before the divide, including a nonpositive denominator.
 move.l #16384,d0
 cmpi.w #4,(a0)
 bne.s 5f
 add.l d0,d0
5: add.l d5,d0
 move.l d6,d7
 lsr.l #8,d7
 cmp.l d7,d0
 ble.w end28
 lsr.l #4,d0
 move.l d6,d7
 lsr.l #4,d7
 divu.w d0,d7
 andi.l #65535,d7
 bne.s 6f
 moveq #1,d7
6: cmp.w d3,d7
 bhi.w end28
 move.w d3,-(sp)
 subi.w #127,d3
 cmp.w d3,d7
 bge.s 7f
 move.w d3,d7
7:
| Horizontal factor per row (Q21): 256 / (H * hypot(256,p)).
 addi.w #100,d4
 add.w d4,d4
 lea {factors},a2
 mulu.w (a2,d4.w),d2
 cmpi.l #524288,d2
 bls.s low28
 addi.l #128,d2
 lsr.l #8,d2
 move.l d2,d0
 lsr.w #1,d0
 addi.l #134217728,d0
 divu.w d2,d0
 andi.l #65535,d0
 movea.l d0,a3
 mulu.w d7,d0
 bra.s scale28
low28:
| Preserve low bits for the camera near the ceiling.
 moveq #6,d4
1: cmpi.l #65535,d2
 bls.s 2f
 lsr.l #1,d2
 subq.w #1,d4
 bra.s 1b
2: move.l d2,d0
 lsr.w #1,d0
 addi.l #536870912,d0
 divu.w d2,d0
 andi.l #65535,d0
 move.l d0,d1
 lsl.l d4,d1
 movea.l d1,a3
 mulu.w d7,d0
 lsl.l d4,d0
scale28:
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
 bpl.s 8f
 neg.l d0
8: move.w (sp),d1
 sub.w d7,d1
 cmpi.w #4,(a0)
 bne.s topRow28
 add.l d7,d0
 add.l d7,d0
 lsr.l #2,d0
 divu.w d7,d0
 bvs.w outside28
 cmpi.w #8192,d0
 bhi.w outside28
 bne.s normal28
 move.l d6,d4
 bpl.s 9f
 neg.l d4
9: move.l d7,d2
 swap d2
 lsr.l #1,d2
 cmp.l d2,d4
 bhi.w outside28
normal28:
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
 bra.w paint28
topRow28:
| Vertical reflection. Use Q7 for R=64, Q9 for its scale,
| including a camera one world unit below the luminaire.
 eori.w #127,d1
 move.l d7,d2
 swap d2
 lsr.l #2,d2
 sub.l d0,d2
 bcs.w outside28
 move.l d7,d4
 lsl.l #7,d4
 cmp.l d4,d2
 bls.s edge28
 add.l d7,d0
 lsr.l #1,d0
 divu.w d7,d0
 add.w d0,d0
 move.w (a2,d0.w),d2
 bra.s topWidth28
edge28:
 lsr.l #4,d4
 lea {edge},a2
 cmp.l d4,d2
 bhi.s scaleEdge28
 lea {tip},a2
 lsl.l #4,d2
scaleEdge28:
 lsl.l #4,d2
 add.l d7,d2
 lsr.l #1,d2
 divu.w d7,d2
 add.w d2,d2
 move.w (a2,d2.w),d2
 lea {CHORDS},a2
topWidth28:
 move.l a1,d3
 addi.l #2048,d3
 lsr.l #8,d3
 lsr.l #4,d3
 mulu.w d3,d2
 move.w 2(a0),d0
 muls.w d3,d0
 asl.l #7,d0
paint28:
 addi.l #6324224,d0
 move.l d0,d4
 sub.l d2,d0
 add.l d4,d2
 swap d0
 swap d2
 jsr {SPAN}
 bra.s advance28
outside28:
 tst.l d6
 bmi.s last28
advance28:
 sub.l d5,d6
 adda.l a3,a1
 addq.w #1,d7
 cmp.w (sp),d7
 bls.w row28
last28:
 addq.l #2,sp
end28:
 movem.l (sp)+,d0-d7/a1-a3/a5-a6
 rts
""")
        self.link(0xcfc8,'lamps28')
        self.link(0xd4a0,'pools28')

    def feet28(self):
        # Use a family median so changing pose never changes the extra
        # offset. World collision boxes are not a measure of a painted foot.
        from statistics import median
        from build_19 import catalog
        tabs=catalog(self.src)
        def last(i,h):
            return max(y for a in tabs[i][1] for y in range(h) if self.src[a+y])
        def base(i,h):
            bottom=last(i,h)
            xx=[2*j+k for j,a in enumerate(tabs[i][1])
                for k,mask in enumerate((0xf0,15))
                if any(c&mask for c in self.src[a+bottom-7:a+bottom+1])]
            return max(xx)-min(xx)+1
        def width(lo,hi,h):
            return median(base(i,h) for i in range(lo,hi))
        ref=width(184,187,42)
        bot=width(226,250,73)
        def coefficient(w):
            # Two pixels between the barrel and big robot references at
            # H=180, Z=1024. Round the correction, saturate at two. Use
            # the first derivative of projected floor Y wrt depth (H/Z²).
            fraction=min(1,max(0,(w-ref)/(bot-ref)))
            return round(4*1024**2/180*fraction)
        red=width(135,165,98)
        crab=width(57,61,98)
        assert (ref,bot,red,crab)==(32,48,41,58)
        # 57..59 as projected by the hologram have a DIFFERENT height
        # from a live crab. Compensate for that sampler's true bottom.
        margins={}
        for i in range(57,60):
            b=last(i,100)
            row=bytes([0]+[max(0,p-((b+1)*256-1)//(25600//p)) for p in range(1,241)])
            if row not in margins:margins[row]=self.add(row)
            margins[i]=margins[row]
        lut=self.add(struct.pack('>III',*(margins[k] for k in range(57,60))))
        assert self.src[0x3bfabe:0x3bfac4].hex()=='4ef9003d5080'
        self.asm(f"""
feet28:
 cmpi.w #0x8006,2(a0)
 beq.w robot28
 cmpi.w #0x811a,2(a0)
 beq.s ground28
 cmpi.w #0x811b,2(a0)
 beq.s ground28
 cmpi.w #0x1b,2(a0)
 bne.w doneFeet28
 cmpi.w #4,d0
 blo.w doneFeet28
 cmpi.w #240,d0
 bhi.w doneFeet28
 cmpi.w #100,20(a0)
 bne.w doneFeet28
ground28:
 cmpi.w #128,d7
 blt.w doneFeet28
 cmp.w 0xffff0f0c,d7
 bge.w doneFeet28
 movem.l d1-d3/a1,-(sp)
 move.w 10(a0),d1
 subq.w #1,d1
 cmpi.w #0x1b,2(a0)
 beq.s holo28
 cmp.w 46(a0),d1
 bgt.s restore28
 bra.s adjust28
holo28:
 cmpi.w #199,d1
 bne.s restore28
 move.w 32(a0),d3
 subi.w #57,d3
 cmpi.w #2,d3
 bhi.s restore28
 lsl.w #2,d3
 lea {lut},a1
 movea.l (a1,d3.w),a1
 moveq #0,d1
 move.w 0xffff2624,d1
 lsl.l #8,d1
 divu.w d7,d1
 move.w d0,d2
 lsr.w #1,d2
 sub.w d1,d2
 addi.w #70,d2
 add.w 0xffff0f1a,d2
 moveq #0,d1
 move.b (a1,d0.w),d1
 sub.w d1,d2
 move.w d2,16(a0)
adjust28:
 move.w #{coefficient(crab)},d3
 cmpi.w #0x811a,2(a0)
 bne.s 1f
 move.w #{coefficient(red)},d3
1: mulu.w 0xffff2624,d3
 move.w d7,d1
 mulu.w d1,d1
 cmp.l d1,d3
 blo.s restore28
 subq.w #1,16(a0)
 move.l d1,d2
 add.l d2,d2
 add.l d2,d1
 cmp.l d1,d3
 blo.s restore28
 subq.w #1,16(a0)
restore28:
 movem.l (sp)+,d1-d3/a1
doneFeet28:
 jmp 0x3bc990
robot28:
 jmp 0x3d5080
""")
        self.link(0x3bfabe,'feet28')


    def install(self,logo=False):
        self.pools28()
        self.feet28()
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
