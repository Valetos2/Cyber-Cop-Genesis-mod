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
        self.asm("""
| Additional map walks share the same cell classifier. Admit an intact
| projector only with room for both the base and the displaced image.
kind26:
 cmpi.b #0x91,d2
 beq.s holo26
 cmpi.b #0xa2,d0
 beq.s lock26
 jmp 0x3bd3fc
lock26:
 jmp 0x3bd40a
holo26:
 cmpi.l #0xffff7bec,0xffff6bc8
 bhi.s no26
 cmpi.l #0xffff51e0,0xffff4fd4
 bhi.s no26
 lea 0xb4bc,a5
 moveq #0,d0
 rts
no26:
 moveq #-1,d0
 rts

| Retain normal near dispatch. Use draw only at long distance,
| without registering a target, changing the map or advancing time.
draw26:
 cmpi.w #27,d0
 beq.s object26
 cmpi.w #5,d0
 bne.s stock26
object26:
 move.w (a0),d0
 cmp.w 0xffff0f0c,d0
 bge.s skip26
 move.l a1,-(sp)
 suba.l a2,a2
 jsr 0xe756
 movea.l (sp)+,a1
skip26:
 jmp 0xcf7e
stock26:
 jmp 0x3bc8b4
""")
        self.link(0x3bd3f6,'kind26')
        self.link(0x3bd4b4,'draw26')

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

    def install(self,logo=False):
        self.hologram26()
        self.options26()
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
