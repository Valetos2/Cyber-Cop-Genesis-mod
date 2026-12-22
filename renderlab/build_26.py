"""Genesis 38t26. Incremental build from the standard 38t25 cartridge."""
from pathlib import Path
import struct
import hashlib
import sys
from build_25 import Update as Earlier
from build_10 import END,fill
from build_19 import catalog,decode

START=0x3bfc18
BASE='3a1b30dc9b2f6b3e233f10ab55791e9b7a848ec71730edf6b37bc70a5505d15c'

class Update(Earlier):
    def __init__(self,data):
        assert hashlib.sha256(data).hexdigest()==BASE
        assert data[START:END]==fill(START,END)
        self.src=data
        self.r=bytearray(data)
        self.pc=START
        self.symbols={}
        self.r[0x1f98ce:0x1f98d3]=b'38t26'

    def hologram26(self):
        # The scaler samples up to and including H. Put a transparent
        # sentinel at H in each direct-access column, preserving rows 0..H-1.
        tables=catalog(self.src)
        frames=set(struct.unpack_from('>4H',self.src,0xb57a))
        assert frames=={57,58,59}
        unique={}
        for i in sorted(frames):
            table,ptrs=tables[i]
            assert len(ptrs)==32
            for j,p in enumerate(ptrs):
                assert p<0xaeee4
                col=decode(self.src,p)[0]
                assert len(col)==100
                if col not in unique:unique[col]=self.add(col+b'\x00')
                struct.pack_into('>I',self.r,table+4*j,unique[col])
        # Index real projector positions per floor at build time. The
        # picture is two cells south of its switch. At the edge of the
        # frustum the switch can be outside even the extended cell walk.
        from visibility_16 import floors
        index=bytearray(64)
        for camp,floor,data in floors(self.src):
            cells=[k for k,b in enumerate(data) if b==0x91]
            if not cells:continue
            struct.pack_into('>H',index,2*(camp*16+floor),len(index))
            for k in cells:
                index.extend(struct.pack('>HHH',k,(k%80)*256+128,(49-k//80)*256+128))
            index.extend(b'\xff\xff')
        table=self.add(index)
        self.asm(f"""
| Check only the live map byte for each possible projector. Keep any
| pair already emitted by the ordinary walk, including its interactions.
extra26:
 lea 0xffff6bcc,a0
 movem.l d0/a1,-(sp)
 cmpi.w #0x102,0xffff026c
 beq.w done26
 move.w 0xffff2606,d0
 cmpi.w #16,d0
 bhs.w done26
 tst.w 0xffff0800
 beq.s game26
 addi.w #16,d0
game26:
 add.w d0,d0
 lea {table},a1
 move.w (a1,d0.w),d0
 beq.w done26
 adda.w d0,a1
 movem.l d1-d7/a2-a6,-(sp)
 move.w 0xffff260c,d0
 lea 0x11508,a2
 move.w (a2,d0.w),d6
 lea 256(a2),a2
 move.w (a2,d0.w),d7
 lea 0xffff305a,a3
candidate26:
 move.w (a1)+,d0
 bmi.w end26
 addq.l #4,a1
 cmpi.b #0x91,(a3,d0.w)
 bne.s candidate26
| Rotate the midpoint, allow one cell longitudinal displacement
| plus lateral clearance. The draw routine enforces the real limit.
 move.w -4(a1),d2
 sub.w 0xffff2622,d2
 move.w -2(a1),d3
 subi.w #256,d3
 sub.w 0xffff2626,d3
 move.w d2,d0
 muls.w d6,d0
 move.w d3,d1
 muls.w d7,d1
 add.l d1,d0
 add.l d0,d0
 swap d0
 cmpi.w #0xc00,d0
 blt.s candidate26
 move.w d0,d4
 subi.w #256,d4
 cmp.w 0xffff0f0c,d4
 bge.s candidate26
 muls.w d7,d2
 muls.w d6,d3
 sub.l d3,d2
 add.l d2,d2
 swap d2
 tst.w d2
 bpl.s abs26
 neg.w d2
abs26:
 lsr.w #1,d0
 addi.w #512,d0
 cmp.w d0,d2
 bhi.s candidate26
 movea.l 0xffff6bc8,a2
 cmpa.l #0xffff7bec,a2
 bhi.s end26
 cmpi.l #0xffff51e0,0xffff4fd4
 bhi.s end26
 movea.l a0,a4
match26:
 cmpa.l a2,a4
 bhs.s create26
 cmpi.w #5,2(a4)
 bne.s another26
 move.w 8(a4),d0
 cmp.w -4(a1),d0
 bne.s another26
 move.w 12(a4),d0
 cmp.w -2(a1),d0
 beq.w candidate26
another26:
 lea 86(a4),a4
 bra.s match26
create26:
 movem.l a0-a3,-(sp)
 lea -16(sp),sp
 movea.l sp,a0
 move.w -4(a1),8(a0)
 move.w -2(a1),12(a0)
 subi.w #128,8(a0)
 subi.w #128,12(a0)
 moveq #0,d0
 jsr 0xb4bc
 lea 16(sp),sp
 movem.l (sp)+,a0-a3
 lea bare26(pc),a4
 move.l a4,4(a2)
 move.l a4,90(a2)
 bra.w candidate26
end26:
 movem.l (sp)+,d1-d7/a2-a6
done26:
 movem.l (sp)+,d0/a1
 jmp 0xb42e
bare26:
 suba.l a2,a2
 jmp 0xe756

| Retain normal near dispatch. Use draw only at long distance,
| without registering a target, changing the map or advancing time.
draw26:
 cmpi.w #27,d0
 beq.s object26
 cmpi.w #5,d0
 bne.s skip26
object26:
 cmpa.l #0xffff6bcc,a0
 blo.s skip26
 cmpa.l #0xffff7c98,a0
 bhs.s skip26
 move.w (a0),d0
 cmp.w 0xffff0f0c,d0
 bge.s skip26
 move.l a1,-(sp)
 suba.l a2,a2
 jsr 0xe756
 movea.l (sp)+,a1
skip26:
 jmp 0xcf7e
""")
        self.link(0xb428,'extra26')
        # Hook the rejection path after walls and doors. No extra
        # per-wall checks. A rejected door has depth >= $1000 in D0.
        self.link(0x3bc8d8,'draw26')

    def options26(self):
        # IDs in the front Options menu. Keep the existing edge detector
        # and reuse its D-pad actions, including endpoint clamping.
        rows=(2,3,4,6,7,9) # sound test, dithering, stripe, renderer, range, sensitivity
        mask=sum(1<<i for i in rows)
        self.asm(f"""
front26:
 move.w 0xffff4416,d0
 cmpi.w #9,d0
 bhi.s idle26
 move.l #{mask},d3
 btst d0,d3
 beq.s idle26
 jmp 0x3a8ae8
idle26:
 jmp 0x3a8b16

| Sleep slider. Use the existing nonzero drag flag for the initial X
| coordinate. A value of 1 denotes actual dragging. Left tap advances
| one step on release. Right tap goes back immediately.
slider26:
 move.w 0xffff01a2,d0
 btst #1,d4
 bne.s minus26
 move.w 0xffff01a4,0xffff0240
 cmpi.w #8,d0
 bhs.s preview26
 addq.w #1,d0
preview26:
 move.w d0,0xffff0242
 jmp 0x183dfc
minus26:
 tst.w d0
 beq.s zero26
 subq.w #1,d0
zero26:
 move.w d0,0xffff0242
 jsr 0x184a34
 jmp 0x183dfc

drag26:
 move.w 0xffff0240,d0
 cmpi.w #1,d0
 beq.s follow26
 sub.w 0xffff01a4,d0
 addq.w #2,d0
 cmpi.w #4,d0
 bls.s steady26
 move.w #1,0xffff0240
follow26:
 jmp 0x184996
steady26:
 rts
""")
        self.link(0x3a8ade,'front26')
        self.word(0x183d7e,0x0244) # ANDI.W #3,D4
        self.word(0x183d80,3)
        self.link(0x183db2,'slider26')
        for p in (0x184a12,0x184a2e):
            self.link(p,'drag26',True)

    def nearby26(self):
        # Nine entries for a 3x3 neighbourhood. The original scan has no
        # terminator if all nine slots are used. Check after the increment,
        # and before both consumers (including a stale index in a GST).
        self.asm("""
next26:
 lea 0xffff2f84,a0
 cmpi.w #9,d1
 blo.s valid26
 moveq #0,d1
valid26:
 jmp 0x6f3c
take26:
 move.w 0xffff2742,d5
 cmpi.w #9,d5
 bhs.s reject26
 jmp 0x6ada
use26:
 move.w 0xffff2742,d0
 cmpi.w #9,d0
 bhs.s reject26
 jmp 0x7288
reject26:
 rts
""")
        self.link(0x6f36,'next26')
        self.link(0x6ad4,'take26')
        self.link(0x7282,'use26')

    def install(self,logo=False):
        self.hologram26()
        self.options26()
        self.nearby26()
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
