"""LAB03: coalesce identical scanlines while walking each edge pair."""
import struct

START = 0x1a3300


def install(rom, assemble):
    site = 0x1a30b0
    assert rom[site:site+4].hex() == '4840d086'
    raw, symbols = assemble(START, code)
    assert START + len(raw) <= 0x1a4000
    assert rom[START:START+len(raw)] == bytes([255])*len(raw)
    rom[START:START+len(raw)] = raw
    struct.pack_into('>Hh', rom, site, 0x6000, symbols['begin']-site-2)


code = """
/* D0,D2 = swapped 16.16 X, D6,D7 = slopes, D1 = current Y (up).
 * Keep LAB02's step BEFORE the first row and both original edge
 * walkers. Never consume a row due to be processed by a new edge. */
begin:
 swap d0
 add.l d6,d0
 swap d0
 swap d2
 add.l d7,d2
 swap d2
group:
 move.w d1,d5
 move.w d0,d3
 move.w d2,d4
more:
 subq.w #1,d1
 cmp.w 0xffff257a,d1
 blt.s flush
 cmp.w 2(a1),d1
 beq.s flush
 cmp.w 2(a3),d1
 beq.s flush
 swap d0
 add.l d6,d0
 swap d0
 swap d2
 add.l d7,d2
 swap d2
 cmp.w d0,d3
 bne.s changed
 cmp.w d2,d4
 beq.s more
changed:
 bsr.s paint
 bra.s group
flush:
 bsr.s paint
 /* Do not walk up the other side of a bottom vertex. The original
  * inclusive loop advances both edges once more, leaving a 1-2px
  * spur at every junction. Y=0 is the hard viewport clip, not an
  * interior boundary; it must still be filled. */
 cmp.w 0xffff257a,d1
 bgt.s resume
 blt.s finished
 tst.w d1
 beq.s resume
finished:
 rts
resume:
 jmp 0x1a3048

/* Inclusive X in D3,D4. Y runs from D5 down to D1+1.
 * D0/D2 have already advanced if the next run is on these edges.
 * The outer "tilted" wrapper saves A0/A2/A5/A6. */
paint:
 cmp.w d3,d4
 bge.s ordered
 exg d3,d4
ordered:
 cmpi.w #191,d3
 bgt.w empty
 tst.w d4
 bmi.w empty
 tst.w d3
 bpl.s left_ok
 moveq #0,d3
left_ok:
 cmpi.w #191,d4
 ble.s right_ok
 move.w #191,d4
right_ok:
 cmpi.w #127,d5
 ble.s top_ok
 moveq #127,d5
top_ok:
 movem.l d0/d2/d6-d7,-(sp)
 move.w d5,d2
 tst.w d1
 bmi.s bottom_ok
 sub.w d1,d2
 subq.w #1,d2
bottom_ok:
 tst.w d2
 bmi.w restore
 /* A5 points to the first group of eight pixels. Preserve the
  * row-dependent choice of pattern in $F051C, including wrapping. */
 lea 0x6348,a0
 add.w d5,d5
 add.w d5,d5
 movea.l (a0,d5.w),a5
 move.w d3,d0
 andi.w #-8,d0
 lsl.w #6,d0
 adda.w d0,a5
 move.w d4,d6
 andi.w #-8,d6
 lsl.w #6,d6
 sub.w d0,d6
 lea (a5,d6.w),a6
 lea 0x136ae,a0
 move.w d6,d0
 andi.w #7,d3
 add.w d3,d3
 add.w d3,d3
 move.l (a0,d3.w),d6
 andi.w #7,d4
 add.w d4,d4
 add.w d4,d4
 move.l 32(a0,d4.w),d7
 moveq #0,d4
 tst.w 0xffff2690
 bpl.s solid
 moveq #4,d4
 not.w d5
 andi.w #28,d5
 bra.s ready
solid:
 moveq #0,d5
ready:
 tst.w d0
 bne.s wide
 or.l d7,d6
single:
 move.l (a4,d5.w),d0
 move.l (a5),d3
 eor.l d0,d3
 and.l d6,d3
 eor.l d0,d3
 move.l d3,(a5)+
 add.w d4,d5
 andi.w #28,d5
 dbra d2,single
 bra.w restore
wide:
 /* Index into a fall-through sequence of full 8-pixel writes.
  * Address is relative to the rightmost word, A6. */
 lsr.w #7,d0
 neg.w d0
 lea last+4(pc,d0.w),a2
multi:
 move.l (a4,d5.w),d0
 move.l (a5),d3
 eor.l d0,d3
 and.l d6,d3
 eor.l d0,d3
 move.l d3,(a5)+
 jmp (a2)
""" + ''.join(f' move.l d0,{-512*n}(a6)\n' for n in range(22,0,-1)) + """
last:
 move.l (a6),d3
 eor.l d0,d3
 and.l d7,d3
 eor.l d0,d3
 move.l d3,(a6)+
 add.w d4,d5
 andi.w #28,d5
 dbra d2,multi
restore:
 movem.l (sp)+,d0/d2/d6-d7
empty:
 rts
"""
