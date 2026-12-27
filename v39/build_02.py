"""39t02. Build from the standard 39t01 ROM and the repository's renderlab."""
import argparse
import hashlib
from pathlib import Path
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'renderlab'))
from build_32 import Patch as Previous, END, fill

BASE = '07f6ff0c49c371d10623512a0b5c5d8ab43ca9d7927f0f6509f544c103113f0d'
START = 0x3ddb7a


class Patch(Previous):
    def __init__(self, data):
        if hashlib.sha256(data).hexdigest() != BASE:
            raise ValueError('Expected standard 39t01')
        self.r = bytearray(data)
        self.src = data
        self.pc = START
        self.symbols = {}
        assert data[START:END] == fill(START, END)

    def barrels(self):
        # Both sets of far strips already call the same classifier.
        # D0.B = unbroken id, D2.B = live id. Preserve the A2/A4 doors.
        self.asm("""
moreObjects:
 cmpi.b #0xa2,d0
 beq.s sideDoor
 cmpi.b #0x95,d0
 beq.s standard
 cmpi.b #0x9c,d0
 bne.s existing
 tst.w 0xffff0800
 beq.s reject
 lea 0x1f0df2,a5
 bra.s room
standard:
 lea 0xb89c,a5
room:
 cmpi.l #0xffff7c42,0xffff6bc8
 bhi.s reject
 moveq #0,d0
 rts
reject:
 moveq #-1,d0
 rts
sideDoor:
 jmp 0x3bd40a
existing:
 jmp 0x3bd3fc
drawFar:
 cmpi.w #7,d0
 beq.s barrel
 jmp 0x3c24a4
barrel:
 jmp 0x3c24b0
""")
        self.link(0x3bd3f6, 'moreObjects')
        self.link(0x3bc8d8, 'drawFar')

    def mask_indicator(self):
        # V remains the configured mode. M is prepare17's live flag.
        # Keep the lab Dxx field, the top line counters and the 39t01 HUD.
        self.asm("""
showMask:
 tst.w 0xffff026c
 bne.s weight
 lea 0xffff9b34,a1
 moveq #13,d0
 jsr 0x2d8482
 moveq #0,d0
 tst.b 0xffff0e84
 sne d0
 neg.b d0
 jsr 0x2d847e
weight:
 jmp 0x3dda6e
""")
        self.link(0x2d8456, 'showMask')

    def roof(self):
        # $1BA0 is the saved map change. Build an origin once per sky
        # pass and once on the uncommon height clamp path. No new RAM.
        # D1 = packed Xmin, Zmin in high bytes. Map row grows south.
        self.asm("""
bounds:
 moveq #0,d1
 move.w 0xffff1ba0,d1
 subi.w #0x6000,d1
 cmpi.w #4000,d1
 bhs.s noHole
 divu.w #80,d1
 moveq #42,d2
 sub.w d1,d2
 swap d1
 subq.w #8,d1
 lsl.w #8,d1
 move.b d2,d1
 swap d1
 move.w #256,d1
 rts
noHole:
 moveq #0,d1
 rts

| D3 and D4 are unsigned cell coordinates. Return EQ inside
| [cx-8,cx+8) x [cz-7,cz+9) clipped to the destructible grid.
inHole:
 move.w d3,d2
 subq.w #1,d2
 cmpi.w #78,d2
 bhs.s outside
 move.w d4,d2
 subq.w #1,d2
 cmpi.w #48,d2
 bhs.s outside
 move.l d1,d2
 swap d2
 move.w d4,d0
 sub.b d2,d0
 cmpi.b #16,d0
 bhs.s outside
 lsr.w #8,d2
 move.w d3,d0
 sub.b d2,d0
 cmpi.b #16,d0
 bhs.s outside
 moveq #0,d0
 rts
outside:
 moveq #1,d0
 rts

| Entry after the normal Parking checks in yard32.
clamp:
 btst d1,(a1,d0.w)
 bne.s unclamped
 movem.l d2-d4,-(sp)
 bsr.w bounds
 beq.s capped
 moveq #0,d3
 moveq #0,d4
 move.b 8(a0),d3
 move.b 12(a0),d4
 bsr.s inHole
 beq.s raised
capped:
 cmp.w d0,d0
 bra.s finished
raised:
 moveq #1,d0
finished:
 movem.l (sp)+,d2-d4
unclamped:
 movem.l (sp)+,d0-d1/a1
 rts

| Reuse the door pass. A5.B is still the old outdoor flag,
| bit 8 marks a valid blast, bit 9 a camera in the opening.
scanRoof:
 | With a clear view of the yard and no active doors all zero
 | nibbles already see sky. Keep that fast path and the outer rim.
 move.l a5,d0
 beq.s interior
 cmpa.l sp,a4
 beq.s ordinary
interior:
 bsr.w bounds
 beq.s ordinary
 move.l a5,d0
 move.b d0,d1
 bne.s ready
 moveq #0,d3
 moveq #0,d4
 move.b 0xffff0f20,d3
 move.b 0xffff0f22,d4
 bsr.w inHole
 bne.s ready
 bset #9,d1
ready:
 movea.l d1,a5
ordinary:
 cmpa.l sp,a4
 bne.s doors
 move.l a5,d0
 beq.s noStars
 suba.l a4,a4
 jmp 0x3dcdae
noStars:
 rts
doors:
 jmp 0x3dd8ae

| Reached only for a star on a transparent pixel. The old per-star
| unit vectors and elevation share a scale of 256. At height 512:
| x = camera.x + vx*(512-eye)/elevation, likewise for z.
| Use the point at the roof, not the cell under the player's feet.
skyPoint:
 move.l a5,d1
 btst #8,d1
 bne.s projected
 jmp 0x3dd8be
projected:
 movem.l d0/d3-d7,-(sp)
 move.w #512,d6
 sub.w 0xffff0f38,d6
 ble.s uncovered
 moveq #0,d7
 move.b -2(a0),d7
 move.w 3228(a0),d3
 move.w 3230(a0),d4
 muls.w d6,d3
 muls.w d6,d4
 move.w 0xffff0f20,d0
 mulu.w d7,d0
 add.l d0,d3
 move.w 0xffff0f22,d0
 mulu.w d7,d0
 add.l d0,d4
 divs.w d7,d3
 divs.w d7,d4
 lsr.w #8,d3
 lsr.w #8,d4
 bsr.w inHole
 beq.s uncovered
 btst #9,d1
 beq.s previous
 | In a breach, sky can extend beyond its edges into the old yard.
 | Keep an intact part of the building opaque.
 cmpi.w #80,d3
 bhs.s uncovered
 cmpi.w #50,d4
 bhs.s uncovered
 moveq #49,d0
 sub.w d4,d0
 mulu.w #80,d0
 add.w d3,d0
 move.w d0,d2
 lsr.w #3,d2
 move.l a1,-(sp)
 lea 0x3dbd1a,a1
 tst.w 0xffff0800
 beq.s 1f
 lea 500(a1),a1
1: btst d0,(a1,d2.w)
 movea.l (sp)+,a1
 beq.s covered
uncovered:
 movem.l (sp)+,d0/d3-d7
 jmp 0x3dd936
previous:
 move.l a4,d0
 bne.s gates
 tst.b d1
 bne.s uncovered
covered:
 movem.l (sp)+,d0/d3-d7
 rts
gates:
 movem.l (sp)+,d0/d3-d7
 jmp 0x3dd8be
""")
        self.link(0x3dda2a, 'clamp')
        self.link(0x3dd89c, 'scanRoof')
        delta = self.symbols['skyPoint'] - 0x3dceda
        assert 0 < delta <= 32767
        self.word(0x3dceda, delta)

    def install(self):
        self.barrels()
        self.mask_indicator()
        self.roof()
        self.r[0x1f98ce:0x1f98d3] = b'39t02'
        for p in (0x120, 0x150):
            self.r[p:p+48] = b'Cyber-Cop_39t02'.ljust(48)
        self.word(398, sum(v for v, in struct.iter_unpack('>H',self.r[512:])) & 65535)
        assert self.r[self.pc:END] == fill(self.pc,END)
        assert self.r[0x200000:0x220000] == self.src[0x200000:0x220000]


def build(data):
    p = Patch(data)
    p.install()
    return bytes(p.r)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source',type=Path)
    parser.add_argument('output',type=Path)
    args = parser.parse_args()
    dst = build(args.source.read_bytes())
    with args.output.open('xb') as f:
        f.write(dst)
    print(dst[398:400].hex().upper(), hashlib.sha256(dst).hexdigest())
