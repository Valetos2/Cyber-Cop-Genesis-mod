"""38t30. Incremental build from a private standard 38t29."""
from pathlib import Path
import struct
import hashlib
import sys
from build_29 import Update as Earlier
from build_10 import END,fill
from visibility_16 import floors

BASE='3c384edb4d4cb06c4c66c8eae35f4f8324fa5dc77d2419a44833b5da861530f3'
START=0x3db7e4

class Update(Earlier):
    def __init__(self,data):
        if hashlib.sha256(data).hexdigest()!=BASE:
            raise ValueError('Expected standard 38t29')
        assert data[START:END]==fill(START,END)
        self.src=data
        self.r=bytearray(data)
        self.pc=START
        self.symbols={}
        self.r[0x1f98ce:0x1f98d3]=b'38t30'

    def sleep30(self):
        # $20E4 advances by 2. Grant 16 Energy every 64 steps.
        # Keep the original accumulator for PSI and for the clock.
        self.asm("""
wake30:
 move.w 0xffff20e4,d0
 move.w d0,d1
 lsr.w #4,d1
 cmpi.w #496,d1
 bls.s 1f
 move.w #496,d1
1: andi.w #496,d1
 lsr.w #3,d0
 andi.w #-16,d0
 jmp 0x70d6
preview30:
 move.w 0xffff20e4,d4
 lsr.w #3,d4
 andi.w #-16,d4
 jmp 0xf9b4c
""")
        self.link(0x70be,'wake30')
        self.link(0xf9b34,'preview30')

    def persist30(self):
        # Keep the defeated-actor bitmap at +2. Timers, properties and
        # placed devices still expire. Include kills after expiry but
        # before leaving the currently loaded floor.
        self.asm("""
expired30:
 clr.w (a4)
 lea 4(a4),a0
 moveq #8,d0
1: clr.w (a0)+
 dbra d0,1b
 rts
afterKills30:
 tst.w (a4)
 bmi.s 1f
 lea 4(a4),a1
 moveq #0,d1
 jmp 0x1f4818
1: jmp 0x1f48aa
""")
        self.link(0x1f4684,'expired30',True)
        self.r[0x1f468a:0x1f468e]=bytes.fromhex('4e714e71')
        self.r[0x1f47cc:0x1f47d2]=bytes.fromhex('4e71')*3
        self.link(0x1f4812,'afterKills30')

    def lamps30(self):
        index=[]
        for c,f,grid in floors(self.src):
            cells=[k for k,b in enumerate(grid) if b==0x9a]
            if not cells:continue
            assert f==6 and c==len(index)
            index.append(self.add(b''.join(struct.pack('>HHH',k,(k%80)*256+128,
                      (49-k//80)*256+128) for k in cells)+b'\xff\xff'))
        assert len(index)==2
        # After the projector pass. Reuse the type-5 drawing path.
        self.asm(f"""
poles30:
 cmpi.w #6,0xffff2606
 bne.w exit30
 tst.w 0xffff026c
 bne.w exit30
 movem.l d0-d7/a0-a6,-(sp)
 lea {index[0]},a1
 tst.w 0xffff0800
 beq.s 1f
 lea {index[1]},a1
1: move.w 0xffff260c,d0
 lea 0x11508,a2
 move.w (a2,d0.w),d6
 lea 256(a2),a2
 move.w (a2,d0.w),d7
 lea 0xffff305a,a3
next30:
 move.w (a1)+,d0
 bmi.w end30
 addq.l #4,a1
 cmpi.b #0x9a,(a3,d0.w)
 bne.s next30
 move.w -4(a1),d2
 sub.w 0xffff2622,d2
 move.w -2(a1),d3
 sub.w 0xffff2626,d3
 move.w d2,d0
 muls.w d6,d0
 move.w d3,d1
 muls.w d7,d1
 add.l d1,d0
 add.l d0,d0
 swap d0
 cmpi.w #0xc00,d0
 blt.s next30
 cmp.w 0xffff0f0c,d0
 bge.s next30
 muls.w d7,d2
 muls.w d6,d3
 sub.l d3,d2
 add.l d2,d2
 swap d2
 tst.w d2
 bpl.s 1f
 neg.w d2
1: lsr.w #1,d0
 addi.w #256,d0
 cmp.w d0,d2
 bhi.s next30
 movea.l 0xffff6bc8,a2
 cmpa.l #0xffff7c42,a2
 bhi.s end30
 cmpi.l #0xffff51e4,0xffff4fd4
 bhi.s end30
 movea.l a0,a4
match30:
 cmpa.l a2,a4
 bhs.s create30
 cmpi.w #5,2(a4)
 bne.s another30
 move.w 8(a4),d0
 cmp.w -4(a1),d0
 bne.s another30
 move.w 12(a4),d0
 cmp.w -2(a1),d0
 beq.w next30
another30:
 lea 86(a4),a4
 bra.s match30
create30:
 movem.l a0-a3,-(sp)
 lea -16(sp),sp
 movea.l sp,a0
 move.w -4(a1),8(a0)
 move.w -2(a1),12(a0)
 subi.w #128,8(a0)
 subi.w #128,12(a0)
 jsr 0xb5ea
 lea 16(sp),sp
 movem.l (sp)+,a0-a3
 move.l #0x3c249c,4(a2)
 bra.w next30
end30:
 movem.l (sp)+,d0-d7/a0-a6
exit30:
 jmp 0xb42e
""")
        self.link(0x3c2496,'poles30')

    def edges30(self):
        # The two sloping parts of a PAN wall use the same integer
        # interpolation as $E514 and $E576. Save context once per edge.
        # D5 fixed X, D6 rolling X, D7 increment, A2 scanline.
        for start,rise in ((0xe504,True),(0xe566,False)):
            label='top30' if rise else 'bottom30'
            lead='move.l d4,d7' if rise else ''
            left,right,y,limit=(0,4,6,2) if rise else (12,8,10,14)
            step,skip=('addq.w #1,d1','bmi.s') if rise else ('subq.w #1,d1','bgt.s')
            low='' if rise else ' cmpi.w #127,d1'
            overflow=' cmpi.w #127,d1\n bgt.s' if rise else ' tst.w d1\n bmi.s'
            back='jmp 0xe52e' if rise else 'rts'
            self.asm(f"""
{label}:
 {lead}
 movem.l d5-d6/a2,-(sp)
 move.w {left}(a1),d5
 moveq #0,d6
 move.w {right}(a1),d6
 move.w {y}(a1),d1
1: swap d6
 sub.l d7,d6
 swap d6
 {step}
 {low}
 {skip} 1b
{overflow} 3f
 movea.w d1,a2
 move.w d5,d0
 move.w d6,d2
 cmp.w d0,d2
 bge.s 2f
 exg d0,d2
2: jsr 0x3da9a8
 move.w a2,d1
 cmp.w {limit}(a1),d1
 bne.s 1b
3: move.w d5,d0
 move.l d6,d2
 movem.l (sp)+,d5-d6/a2
 {back}
""")
            self.link(start,label)

    def corners30(self):
        # The old 4*x+z index aliases corners of parallel walls spaced
        # four cells apart. 17*x+z uses all slots on both cardinal axes.
        # Compare the complete pair of world coordinates on every lookup.
        for i,p in enumerate((0xd354,0xd38c,0xd3cc,0xd412)):
            dx='addi.l #0x01000000,d2' if i in (1,2) else ''
            dz='addi.w #256,d2' if i in (2,3) else ''
            self.asm(f"""
corner30_{i}:
 move.l 0xffff2276,d2
 {dx}
 {dz}
 move.w d2,12(a0)
 clr.w 10(a0)
 move.l d2,d4
 swap d4
 move.w d4,8(a0)
 lsr.w #4,d4
 add.b 8(a0),d4
 add.b 12(a0),d4
 andi.w #63,d4
 lsl.w #4,d4
 lea 0xffff0900,a4
 adda.w d4,a4
 cmp.l (a4),d2
 beq.s 1f
 move.l d2,(a4)
 lea 0xffff0d00,a3
 movem.l (a3),d0/d2
 add.l {16+i*8}(a3),d0
 add.l {20+i*8}(a3),d2
 add.l d0,d0
 add.l d2,d2
 swap d0
 swap d2
 lea 0xffff261a,a3
 move.l #512,d6
 jsr 0xf7722
 add.w 0xffff0f1a,d1
 add.w 0xffff0f1a,d6
 movem.w d0-d1/d6-d7,4(a4)
 bra.s 2f
1: movem.w 4(a4),d0-d1/d6-d7
2: movem.w d0-d1/d6-d7,{8+8*i}(a1)
 st {i}(a2)
 moveq #0,d4
 moveq #0,d0
 rts
""")
            self.link(p,'corner30_'+str(i))

    def install(self,logo=False):
        self.sleep30()
        self.persist30()
        self.lamps30()
        self.edges30()
        self.corners30()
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
