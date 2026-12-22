"""38t29 from a private, unmodified 38t28 (standard intro)."""
import hashlib
from pathlib import Path
import struct
import sys
from build_28 import Update as Earlier
from build_10 import END, fill
import visual_29

class Update(Earlier):
    def __init__(self,data):
        if hashlib.sha256(data).hexdigest()!=visual_29.BASE:
            raise ValueError('Expected standard 38t28')
        self.src=data
        self.r=bytearray(data)
        self.pc=visual_29.START
        self.symbols={}
        self.r[0x1f98ce:0x1f98d3]=b'38t29'

    def install(self,logo=False):
        visual_29.install(self)
        # Reconnect both original 38t26 sites. The initial transfer and
        # profile refresh now bypass the t27 overlay. No rating changes.
        struct.pack_into('>HI',self.r,0xf60a,0x4eb9,0x2580)
        struct.pack_into('>HI',self.r,0xfaa2,0x43f9,0xfaf4)
        # Last digit of "gun 1  127" is in the spare HUD cell at $E93A.
        # All redraws, including expiry and switches, share this loop.
        assert self.src[0xf9338:0xf933a]==bytes([0,13])
        self.word(0xf9338,14)
        self.asm("""
gap29:
 move.w 0xffff21ba,d7
 andi.w #63,d7
 cmpi.w #4,d7
 bhi.s 1f
 move.b #32,(a0)+
1: andi.l #255,d0
 rts

agent29:
 move.w 44(a1),d5
 cmpi.b #0x1c,3(a1)
 bne.s 1f
 cmpa.l #0xffff4412,a0
 bne.s 1f
 moveq #64,d5
1: sub.w d5,d4
 rts

gray29:
 move.w 44(a1),d5
 cmpa.l #0xffff4412,a1
 bne.s 1f
 cmpi.b #0x1c,3(a0)
 bne.s 1f
 | Movement only. Check caller of $9F44 above three return addresses.
 cmpi.l #0xbdb4,12(sp)
 bne.s 1f
 | $9F76 also reads the real moving half-width 128 twice.
 | Leave that record untouched. 128+192 = 64+256 on both axes.
 move.w #192,d5
1: sub.w d5,d3
 rts
""")
        self.link(0x3bfbc2,'gap29',True)
        self.link(0xb326,'agent29',True)
        self.link(0x9f82,'gray29',True)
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
