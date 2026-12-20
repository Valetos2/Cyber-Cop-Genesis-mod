"""Right-hand Equipment silhouette. No synthetic pad actions or extra RAM."""
import json
import struct
from pathlib import Path

MOUSE = json.loads((Path(__file__).resolve().parents[1]/'v35c/symbols.json').read_text())

# Native 320x224, include the one-pixel frame. The main ten regions
# correspond to $6810. The three baked-in plates follow Amiga / ST order.
# Slot 32 clears its icon first; $99DE then writes the five clock tiles.
BOXES = (
    (287, 297, 15, 25, 0),   # head
    (271, 281, 39, 49, 4),
    (287, 297, 31, 49, 8),      # chest
    (303, 313, 39, 49, 12),
    (271, 281, 55, 62, 16),
    (288, 296, 55, 61, 20),     # belt: Flying Lead
    (303, 313, 55, 62, 24),
    (271, 279, 65, 70, 28),     # Compass
    (305, 313, 65, 70, 32),     # clock
    (271, 278, 71, 81, 36),
    (279, 289, 71, 89, 40),
    (295, 305, 71, 89, 44),
    (306, 313, 71, 81, 48),
)


def install(r, labels):
    p = MOUSE['free_down']
    assert r[p:p+14] == bytes.fromhex('08050000 67000012 2039ffff01b0')
    assert r[p+14:p+20] == bytes.fromhex('67000008 4eb9')
    assert r[0x6e98:0x6ea0] == bytes.fromhex('740141f9ffff2f50')
    struct.pack_into('>HI', r, p+8, 0x4eb9, labels['equipment_click'])


ASM = """
/* Free pointer, fresh left edge only. The caller saves all registers.
   Return the original UI target and flags for existing buttons. */
equipment_click:
    move.l 0xffff01b0,d0
    bne.s eq_return
    cmpi.l #0x7070,0xffff26b8
    beq.s eq_none
    move.w 0xffff01a4,d0
    cmpi.w #271,d0
    blo.s eq_none
    move.w 0xffff01a6,d1
    lea eq_boxes(pc),a0
    moveq #""" + str(len(BOXES)-1) + """,d7
eq_box:
    cmp.w (a0),d0
    blo.s eq_skip
    cmp.w 2(a0),d0
    bhs.s eq_skip
    cmp.w 4(a0),d1
    blo.s eq_skip
    cmp.w 6(a0),d1
    blo.s eq_match
eq_skip:
    lea 10(a0),a0
    dbra d7,eq_box
eq_none:
    moveq #0,d0
eq_return:
    rts

/* Enumerate the first occurrence of each distinct byte in this group.
   Broken and working copies are separate, exactly like $6E9A.
   Use the first different item as wrap target if we pass the end. */
eq_match:
    move.w 8(a0),d2
    lea 0xffff2f50,a1
    cmpi.w #32,d2
    bne.s eq_pocket
    tst.b 32(a1)
    bmi.s eq_none
    moveq #32,d1
    jsr 0x6e98
    jsr 0x99de
    moveq #0,d0
    rts
eq_pocket:
    /* Lab starts with the lead in the head group. */
    cmpi.w #20,d2
    bne.s eq_regular
    tst.w lab
    beq.s eq_regular
    tst.b 20(a1)
    bpl.s eq_regular
    moveq #6,d0
    bra.w eq_select
eq_regular:
    lea (a1,d2.w),a0
    move.w 0xffff21ba,d6
    moveq #-1,d5
    moveq #0,d4
    moveq #0,d2
eq_slot:
    move.b (a0,d2.w),d0
    bmi.s eq_next
    move.w d2,d3
eq_unique:
    subq.w #1,d3
    bmi.s eq_new
    cmp.b (a0,d3.w),d0
    beq.s eq_next
    bra.s eq_unique
eq_new:
    cmp.b d6,d0
    bne.s eq_other
    moveq #1,d4
    bra.s eq_next
eq_other:
    tst.w d4
    bne.s eq_select
    tst.b d5
    bpl.s eq_next
    move.b d0,d5
eq_next:
    addq.w #1,d2
    cmpi.w #4,d2
    blo.s eq_slot
    move.b d5,d0
    bmi.w eq_none

/* Same ID can live in another group. Native scrolling coalesces copies,
   so enter $6E98 at the global first copy, never at a later duplicate. */
eq_select:
    moveq #0,d1
eq_find:
    cmp.b (a1,d1.w),d0
    beq.s eq_apply
    addq.w #1,d1
    cmpi.w #52,d1
    blo.s eq_find
    bra.w eq_none
eq_apply:
    jsr 0x6e98
    moveq #0,d0
    rts
eq_boxes:
""" + ''.join('    .word ' + ','.join(map(str, box)) + '\n' for box in BOXES)
