"""38t16: one visual mouse cursor update per game VBlank, no extra poll."""
from pathlib import Path
import hashlib,struct,sys
from build_14 import Patch
from build_10 import END,fill

BASE='88c8a9e7e2c2719ac085b6dd2a1ebca8283ec4fad9e336ced46d38ebb4de9f57'
START=0x30be7a

class Update(Patch):
    def __init__(self,data):
        assert hashlib.sha256(data).hexdigest()==BASE
        assert data[START:END]==fill(START,END)
        self.r=bytearray(data)
        self.pc=START
        self.symbols={}
        self.r[0x1f98ce:0x1f98d3]=b'38t16'

    def cursor(self):
        self.asm("""
.equ stage,0xffff0f80
.equ valid,0xffff0f88
.equ consuming,0xffff0f89
.equ sat,0xffff29c8
.equ mode,0xffff26b8
.equ pointer,0xffff01a0
.equ enabled,0xffff0200

/* The ordinary consumer still snapshots relative motion and button edges
   in one critical section. Retain the base for a VBlank that interrupts
   the consumer while it is updating the axes and their remainders. */
session16:
 clr.w valid
 jmp 0x18436c
take16:
 move.l 0xffff01a4,0xffff0f8a
 move.l 0xffff01bc,0xffff0f8e
 st consuming
 jmp 0x184826
moved16:
 sf consuming
 jmp 0x1847e0
finish16:
 sf consuming
 jmp 0x184fac

/* Within the existing poll's MOVEM. Same timing of reads at the port.
   No VDP access here. Build the first SAT record for the next flyback. */
poll16:
 jsr 0x18013c
 moveq #0,d5
 move.b valid,d5
 sf valid
 move.l 0xffff0184,d0
 or.l 0xffff0188,d0
 bne.s moving16
 tst.b consuming
 bne.s moving16
 /* Net zero after a reversal must repaint the committed position once. */
 subq.b #1,d5
 ble.w done16
 bra.s prepare16
moving16:
 moveq #2,d5
prepare16:
 cmpi.l #0x4d38,0xffff2794
 bne.w done16
 bsr.w owns16
 bne.w done16
 lea pointer,a0
 move.w 2(a0),d1
 cmpi.w #8,d1
 bhi.w done16
 add.w d1,d1
 lea 0x18d000,a1
 move.w (a1,d1.w),d1
 tst.b consuming
 beq.s current16
 /* Apply the in-flight snapshot first, including its clamp. A second
    poll after a fast reversal then starts from exactly that endpoint. */
 lea 0xffff0f8a,a1
 movem.w (a1),d2-d3
 movem.w 4(a1),d6-d7
 lea 0xffff0230,a0
 bsr.w step16
 bra.s delta16
current16:
 movem.w 4(a0),d2-d3
 movem.w 28(a0),d6-d7
delta16:
 lea 0xffff0184,a0
 bsr.w step16
shape16:
 move.w 0xffff29c4,d4
 cmpi.l #0x2106,mode
 bne.s arrow16
 move.w d2,d0
 subi.w #64,d0
 cmpi.w #192,d0
 bhs.s arrow16
 move.w d3,d0
 subq.w #8,d0
 cmpi.w #128,d0
 bhs.s arrow16
 addi.w #120,d2
 addi.w #120,d3
 addi.w #44,d4
 move.w #0x500,d0
 bra.s record16
arrow16:
 addi.w #116,d2
 addi.w #124,d3
 addi.w #20,d4
 move.w #0x900,d0
record16:
 lea stage,a1
 move.w d3,(a1)+
 move.b 0xffff29cb,d0
 move.w d0,(a1)+
 move.w d4,(a1)+
 move.w d2,(a1)
 move.b d5,valid
done16: rts
step16:
 move.w 2(a0),d0
 beq.s y16
 muls.w d1,d0
 moveq #0,d4
 move.w d6,d4
 add.l d4,d0
 move.w d0,d6
 andi.w #7,d6
 asr.l #3,d0
 add.w d0,d2
 bpl.s 1f
 moveq #0,d2
1: cmpi.w #319,d2
 ble.s y16
 move.w #319,d2
y16:
 move.w 6(a0),d0
 beq.s stepped16
 muls.w d1,d0
 moveq #0,d4
 move.w d7,d4
 add.l d4,d0
 move.w d0,d7
 andi.w #7,d7
 asr.l #3,d0
 sub.w d0,d3
 bpl.s 2f
 moveq #0,d3
2: cmpi.w #223,d3
 ble.s stepped16
 move.w #223,d3
stepped16: rts

/* Z set when mouse pointer is active. Do not steal sleep's pad cursor,
   the lift's locked pointer, or the aiming sprite in mouselook. */
owns16:
 tst.w enabled
 beq.s no16
 tst.w pointer
 beq.s no16
 tst.b 0xffff0192
 beq.s no16
 tst.w 0xffff0274
 beq.s no16
 cmpi.w #0x5348,0xffff0206
 bne.s no16
 cmpi.l #0x7070,mode
 bne.s lift16
 tst.b 0xffff0118
 beq.s yes16
 tst.b 0xffff0862
 bne.s no16
 bra.s yes16
lift16:
 cmpi.l #0x8d42,mode
 bne.s yes16
 cmpi.w #0xb1,0xffff7dca
 beq.s no16
yes16: moveq #0,d0
 rts
no16: moveq #1,d0
 rts

/* Three short updates. Existing 5-sprite DMA handles every fourth:
   never change the link byte it builds for the rest of the chain. */
blank16:
 tst.b valid
 beq.s ordinary16
 move.w 0xffff2798,d0
 andi.w #3,d0
 beq.s ordinary16
 bsr.s owns16
 bne.s ordinary16
 lea 0xc00000,a0
 lea stage,a1
 move.w #0x8f02,4(a0)
 move.l #0x5c000003,4(a0)
 move.l (a1)+,(a0)
 move.l (a1)+,(a0)
ordinary16:
 tst.b 0xffff2240
 jmp 0x4d3e
fourth16:
 tst.b valid
 beq.s original16
 bsr.w owns16
 bne.s original16
 lea stage,a1
 lea sat,a0
 move.l (a1)+,(a0)+
 move.l (a1)+,(a0)
 rts
original16: jmp 0x183818
""")
        for p,key,old in (
            (0x2d7d7a,'session16',0x18436c),
            (0x1832a4,'take16',0x184826),(0x1834e0,'moved16',0x1847e0),
            (0x1835e6,'finish16',0x184fac),(0x180314,'poll16',0x18013c),
            (0x184f96,'fourth16',0x183818)):
            assert self.r[p:p+6]==struct.pack('>HI',0x4eb9,old)
            self.link(p,key,True)
        assert self.r[0x4d38:0x4d3e]==bytes.fromhex('4a39ffff2240')
        self.link(0x4d38,'blank16')

def build(source,out):
    base=Path(source).read_bytes()
    a=Update(base)
    a.cursor()
    assert a.r[a.pc:END]==fill(a.pc,END)
    assert a.r[0x200000:0x220000]==base[0x200000:0x220000]
    a.word(398,sum(t for t, in struct.iter_unpack('>H',a.r[512:]))&65535)
    print(hex(a.pc),END-a.pc,a.r[398:400].hex(),hashlib.sha256(a.r).hexdigest())
    Path(out).write_bytes(a.r)

if __name__=='__main__':build(sys.argv[1],sys.argv[2])
