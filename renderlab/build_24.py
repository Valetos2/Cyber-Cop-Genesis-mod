"""38t24 from the owner's standard 38t23 ROM. Use --logo for the alternate intro."""
import struct,hashlib,sys
from pathlib import Path
from build_23 import Update as Earlier
from build_10 import fill,END

START=0x3bd026
class Update(Earlier):
    def __init__(self,data):
        assert hashlib.sha256(data).hexdigest()=='a7b44ab3ab5d4b54928d00ca55ad0f89aa7f5fbad2270c3d96d18c8d38fa540b'
        assert data[START:END]==fill(START,END)
        self.src=data
        self.r=bytearray(data)
        self.pc=START
        self.symbols={}
        self.r[0x1f98ce:0x1f98d3]=b'38t24'

    def inventory24(self):
        # $55BA checks the selectable cursor node. Retain the old execution
        # filter in foreign panels. A full owner is a no-op, not a cursor trap.
        self.asm("""
node24:
 cmpi.l #0x2106,0xffff26b8
 bne.s 1f
 jmp 0xf8bac
1: jmp 0xf8ba0
refill24:
 cmpi.w #3,0xffff272e
 bhs.s reject24
 moveq #18,d0
 jsr 0x3bc1e8
 bmi.s reject24
 jmp 0x84e6
chem24:
 cmpi.w #3,0xffff272c
 bhs.s reject24
 moveq #20,d0
 jsr 0x3bc1e8
 bmi.s reject24
 jmp 0x83d2
reject24:
 rts

| Terminal only, after card and lead have both been accepted.
supply24:
 move.w 0xffff2a28,0xffff2a26
 move.w 0xffff2a30,0xffff2a2e
 jmp 0x7ca0

| Also remember the terminal for manual gun charging. Bit 1 is the
| logged-in state. Save nothing on opening a gun from any other screen.
gun24:
 clr.b 0xffff0f3b
 cmpi.l #0x7c42,0xffff26b8
 bne.s 1f
 move.b #1,0xffff0f3b
 tst.b 0xffff26eb
 beq.s 1f
 move.b #3,0xffff0f3b
1: st 0xffff26e2
 jmp 0x85f8
charged24:
 move.w #15,d1
 jsr 0x7994
 bra.s leave24
check24:
 btst #7,0xffff0005
 bne.s returned24
leave24:
 tst.b 0xffff0f3b
 beq.s world24
 move.w 0xffff0f3a,-(sp)
 clr.b 0xffff0f3b
 jsr 0x7b86
 move.w (sp)+,d0
 st 0xffff0f3a
 btst #1,d0
 beq.s returned24
 st 0xffff26eb
returned24:
 rts
world24:
 jmp 0x2190
""")
        # Undo only the 38t23 shortcut for item 06. Native cable logic
        # at $7602 is shared by the terminal, Power Pack and gun.
        self.code(0x3bc10e,0x3bc116,'nop')
        for p,k in [(0x55ba,'node24'),(0x3bc184,'refill24'),(0x3bc192,'chem24'),
                    (0x7c96,'supply24'),(0x85f2,'gun24'),(0x86ce,'charged24'),(0x86da,'check24')]:
            self.link(p,k)

    def options24(self):
        # Reserve a trailing blank when switching back to PAUSE.
        self.asm("""
label24:
 cmpa.l #0x3bc3d4,a5
 bne.s 1f
 lea cheats24(pc),a5
 bra.s 2f
1: lea normal24(pc),a5
2: move.w #0xe8a2,d3
 moveq #6,d7
 jmp 0x3bc3ba
normal24: .ascii " pause "
cheats24: .ascii " cheats"
source24:
 tst.b 0xffff270f
 bne.s skip24
 jmp 0x18562c
arrival24:
 tst.b 0xffff270f
 bne.s bypass24
 jmp 0x1f23ca
bypass24:
 move.w d3,(a0)
 st 0xffff2700
 jmp 0x8ea6
skip24:
 rts
""")
        self.link(0x3bc3b4,'label24')
        self.link(0xf838e,'source24')
        self.link(0x8e9e,'arrival24')

    def psi24(self):
        good,bad=[struct.unpack_from('>H',self.src,0xf9cf2+4*i)[0] for i in [22,15]]
        assert (good,bad)==(0x33,0x2c)
        self.asm(f"""
cast24:
 sf 0xffff270a
 st 0xffff0f3a
 cmpi.w #28,d0
 beq.s eye24
 move.w d0,-(sp)
 jsr (a0)
 move.w (sp)+,d1
 cmpi.w #4,d1
 bne.s classify24
 move.w #0xccc,d1
 jsr 0x724e
 bra.s positive24
classify24:
 cmpi.w #8,d1
 beq.s positive24
 cmpi.w #20,d1
 beq.s positive24
 cmpi.w #12,d1
 beq.s negative24
 cmpi.w #24,d1
 beq.s negative24
 moveq #0x2f,d0
 jmp 0x1f97c0
negative24:
 moveq #{bad},d0
 jmp 0x1f97c0
positive24:
 moveq #{good},d0
 jmp 0x1f97c0
eye24:
 jmp (a0)
""")
        self.link(0x1f97b0,'cast24')

    def band24(self):
        self.asm("""
solid24:
 tst.b 0xffff0107
 beq.s legacy24
 cmpi.w #6,0xffff2690
 bhi.s legacy24
 move.w 0xffff2690,d7
 movem.l d0-d1/a2,-(sp)
 lea 0xffff284c,a2
 move.w d7,d0
 add.w d0,d0
 move.w (a2,d0.w),d1
next24:
 addq.w #1,d7
 addq.w #2,d0
 cmpi.w #7,d7
 bhs.s taken24
 cmp.w (a2,d0.w),d1
 beq.s next24
taken24:
 movem.l (sp)+,d0-d1/a2
 jmp 0xf03c0
legacy24:
 jmp 0x1e26b4
""")
        self.link(0xf03ba,'solid24')

    def movement24(self):
        # Only the player uses this hook. The corner tests in $B2AA clear a
        # collision when feet > top. Stand one internal unit above that plane.
        self.asm("""
.equ vy,0xffff243e
.equ hover,0xffff26e5
.equ jet,0xffff26e4
.equ jumpflag,0xffff26e8
vertical24:
 move.w 46(a0),d1
 move.w d1,d2
 lsr.w #1,d2
 move.w 10(a0),d0
 cmp.w d1,d0
 ble.w nativeFloor24
 movem.l d3-d7/a1-a3,-(sp)
 bsr.w support24
 cmp.w d1,d0
 bgt.s airborne24
 clr.w vy
 tst.b jumpflag
 beq.s height24
 move.w #50,vy
 addi.w #50,d0
 bra.s height24
airborne24:
 tst.w vy
 bne.s gravity24
 tst.b hover
 bne.s height24
 tst.b jet
 bne.s height24
gravity24:
 subi.w #10,vy
 add.w vy,d0
 cmp.w d1,d0
 bgt.s height24
 move.w d1,d0
 clr.w vy
height24:
 bsr.w cap24
 movem.l (sp)+,d3-d7/a1-a3
 rts
nativeFloor24:
 jmp 0xb3e2
cap24:
 move.w #512,d2
 sub.w 46(a0),d2
 cmp.w d2,d0
 blt.s 1f
 move.w d2,d0
 clr.w vy
1: move.w d0,10(a0)
 rts

| Highest grounded physical object under one of the collision corners.
| Only if the old feet are already clear. Never teleport into a solid.
support24:
 move.w d0,d7
 sub.w d1,d7
 move.w 8(a0),d3
 move.w 12(a0),d4
 move.w 48(a0),d5
 add.w d5,d3
 add.w d5,d4
 add.w d5,d5
 lea 0xffff305a,a1
 lea 0x11478,a3
 tst.w 0xffff0800
 beq.s 1f
 lea 0x257f36,a3
1: bsr.s corner24
 sub.w d5,d4
 bsr.s corner24
 sub.w d5,d3
 bsr.s corner24
 add.w d5,d4
corner24:
 cmpi.w #0x5000,d3
 bhs.s empty24
 cmpi.w #0x3200,d4
 bhs.s empty24
 move.w d4,d6
 lsr.w #7,d6
 andi.w #0xfe,d6
 lea 0xffff404a,a2
 move.w (a2,d6.w),d6
 move.w d3,d2
 lsr.w #8,d2
 add.w d2,d6
 moveq #0,d2
 move.b (a1,d6.w),d2
 bpl.s empty24
 andi.w #63,d2
| Detector base, plant, projector, chair, table, barrel, crate,
| Mission barrel and chairs. No beam, hanging fixture or wall panel.
 lea feet24(pc),a2
 tst.b (a2,d2.w)
 beq.s empty24
 lsl.w #2,d2
 move.w 2(a3,d2.w),d6
 ble.s empty24
 cmp.w d7,d6
 bge.s empty24
 add.w 46(a0),d6
 addq.w #1,d6
 cmp.w d1,d6
 ble.s empty24
 move.w d6,d1
empty24:
 rts
feet24:
 .byte """+','.join(str(int(i in (10,15,17,19,20,21,25,28,29,30))) for i in range(64))+"""
float24:
 st hover
 movem.l d0-d7/a0-a3,-(sp)
 lea 0xffff4412,a0
 move.w 46(a0),d1
 move.w 10(a0),d0
 cmp.w d1,d0
 ble.s rise24
 bsr.w support24
 cmp.w d1,d0
 ble.s rise24
 clr.w vy
 bra.s levitated24
rise24:
 move.w d1,d0
 addi.w #50,d0
 move.w #50,vy
levitated24:
 bsr.w cap24
 movem.l (sp)+,d0-d7/a0-a3
 jmp 0x6ac6
camera24:
 cmpi.w #511,d0
 ble.s 1f
 move.w #511,d0
1: move.w d0,10(a1)
 move.w 12(a0),d0
 jmp 0xb014
""")
        self.link(0xb3aa,'vertical24')
        self.link(0x6a54,'float24')
        self.link(0xb00c,'camera24')

    def install(self,logo=False):
        self.inventory24()
        self.options24()
        self.psi24()
        self.band24()
        self.movement24()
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
