| Cyber-Cop MD 39t06 and 32X 06. All addresses relative to 05 (11B1/0C1F).
| Hooks replace whole instructions. Out-of-reach exits skip hit sounds too.
    .text
    .macro strike power, resume, miss
    bsr.w contact
    bne.s 1f
    moveq #\power,d4
    jsr 0xacfe
    jmp \resume
1:  jmp \miss
    .endm
grey:
    strike 6, 0xc414, 0xc42a
    .org 0x20
ranged:
    strike 6, 0xc64e, 0xc664
    .org 0x40
crab:
    strike 10, 0xc83e, 0xc854
    .org 0x60
green:
    strike 8, 0xc978, 0xc978
    .org 0x80
mission:
    strike 8, 0x1f0c18, 0x1f0c18

| Type 04 has two entry points and a ten-update attack. A door can
| close or the player can turn a corner during the attack.
    .org 0xa0
normal:
    bsr.w contact
    bne.s 1f
    move.w #10,56(a0)
    jmp 0xcb72
1:  jmp 0xcb9c
    .org 0xc0
alarm:
    bsr.w contact
    bne.s 1f
    move.w #10,56(a0)
    jmp 0xcd5c
1:  jmp 0xcd88
    .org 0xe0
repeat:
    bsr.w contact
    bne.s 1f
    jsr 0x5054
    andi.w #3,d0
    jmp 0xcc36
1:  jmp 0xbd5e

| Before scheduling BCA2. Once attached the bot is on the player.
    .org 0x100
attach:
    bsr.w contact
    bne.s 1f
    move.w #50,0xffff2220
    jmp 0xbc84
1:  jmp 0xbc96
    .org 0x120
bite:
    bsr.w contact
    bne.s 1f
    jsr 0x1f4b2a
1:  jmp 0xa66e

| The native projectile box can overlap the player before the projectile
| reaches a wall. A false collision must not consume the shot or deal damage.
    .org 0x140
overlap:
    cmpa.l #0xffff4412,a1
    bne.s live
    bsr.w impact
    bne.s ignore
live:
    move.l 74(a1),d4
    beq.s empty
    jmp 0xaa5a
empty:
    jmp 0xaa66
ignore:
    jmp 0xaa48

| The eight 64-unit substeps at AA10 can skip a tile near a corner.
| Test the swept path on cell changes, then keep the native end test
| for scenery, destructible objects and changes in height. +34 is owner.
    .org 0x180
flight:
    add.w d4,d0
    add.w d5,d2
    cmpi.w #2,52(a0)
    beq.s advance
    move.w 8(a0),d1
    eor.w d0,d1
    move.w 12(a0),d3
    eor.w d2,d3
    or.w d3,d1
    cmpi.w #256,d1
    bcs.s advance
    bsr.w sweep
    bmi.s stop
    bne.w face
advance:
    move.w d0,8(a0)
    jmp 0xaa18
stop:
    jmp 0xaa6a

| Z=1 clear, Z=0 blocked. No reserved RAM, all input registers preserved.
    .org 0x1c0
contact:
    movem.l d0-d7/a2-a4,-(sp)
    | A door at phase 5 is still too low for a melee attack.
    movea.w #192,a3
    movea.w #192,a4
    bra.s player
impact:
    movem.l d0-d7/a2-a4,-(sp)
    move.w 10(a0),d1
    bsr.s height
player:
    move.w 0xffff441a,d2
    move.w 0xffff441e,d3
    bra.s trace
sweep:
    movem.l d0-d7/a2-a4,-(sp)
    move.w d2,d3
    move.w d0,d2
    move.w 10(a0),d1
    add.w d6,d1
    bsr.s height
    bra.s trace
height:
    movea.w d1,a3
    movea.w d1,a4
    adda.w 46(a0),a3
    suba.w 46(a0),a4
    rts

| Exact grid walk for two points in the current 80x50 map. The two
| products stay under 20480*12800. Crossing counts bound the loop.
trace:
    move.w 8(a0),d0
    move.w 12(a0),d1
    cmpi.w #20480,d0
    bhs.w blocked
    cmpi.w #12800,d1
    bhs.w blocked
    cmpi.w #20480,d2
    bhs.w blocked
    cmpi.w #12800,d3
    bhs.w blocked
    move.w d2,d7
    move.w d3,d6
    sub.w d0,d7
    sub.w d1,d6
    lsr.w #8,d0
    lsr.w #8,d1
    lsr.w #8,d2
    lsr.w #8,d3
    sub.w d0,d2
    sub.w d1,d3
    mulu.w #80,d1
    lea 0xffff3faa,a2
    suba.w d1,a2
    adda.w d0,a2
    move.w d2,d0
    move.w d3,d1
    moveq #0,d4
    move.b 9(a0),d4
    moveq #-1,d2
    tst.w d7
    bmi.s xneg
    moveq #1,d2
    neg.w d4
    addi.w #256,d4
    bra.s zstep
xneg:
    neg.w d7
    neg.w d0
zstep:
    moveq #0,d5
    move.b 13(a0),d5
    moveq #80,d3
    tst.w d6
    bmi.s zneg
    moveq #-80,d3
    neg.w d5
    addi.w #256,d5
    bra.s times
zneg:
    neg.w d6
    neg.w d1
times:
    mulu.w d6,d4
    mulu.w d7,d5
    andi.l #0xffff,d6
    andi.l #0xffff,d7
    lsl.l #8,d6
    lsl.l #8,d7
walk:
    bsr.s tile
    beq.s empty_cell
    tst.w d0
    bne.s blocked
    tst.w d1
    bne.s blocked
    | The destination itself is solid. Keep the native impact point.
    moveq #1,d0
    bra.s restore
empty_cell:
    tst.w d0
    bne.s canx
    tst.w d1
    beq.s clear
    bra.s crossz
canx:
    tst.w d1
    beq.s crossx
    cmp.l d5,d4
    bhi.s crossz
    blo.s crossx
    | Touching the tip of a single wall is allowed. Two solid
    | side neighbours leave no diagonal passage.
    adda.w d2,a2
    bsr.s tile
    suba.w d2,a2
    beq.s diagonal
    adda.w d3,a2
    bsr.s tile
    suba.w d3,a2
    bne.s blocked
diagonal:
    adda.w d2,a2
    subq.w #1,d0
    add.l d6,d4
crossz:
    adda.w d3,a2
    subq.w #1,d1
    add.l d7,d5
    bra.s walk
crossx:
    adda.w d2,a2
    subq.w #1,d0
    add.l d6,d4
    bra.s walk
blocked:
    moveq #-1,d0
    bra.s restore
clear:
    moveq #0,d0
restore:
    movem.l (sp)+,d0-d7/a2-a4
    rts

| Only active solid tiles and door panels. Bit 6 encodes orientation.
| Raising phases use the vertical intervals at 11478 / 257F36.
| 08/48 (unlocked), 43 (trigger), scenery and breaches stay clear.
tile:
    movem.l d0,-(sp)
    move.b (a2),d0
    bpl.s open
    andi.b #63,d0
    cmpi.b #1,d0
    beq.s solid
    cmpi.b #4,d0
    beq.s solid
    cmpi.b #34,d0
    beq.s solid
    cmpi.b #36,d0
    beq.s solid
    cmpi.b #5,d0
    bne.s raised
    cmpa.w #150,a3
    bge.s solid
    bra.s open
raised:
    cmpi.b #6,d0
    beq.s lintel
    cmpi.b #7,d0
    bne.s open
    cmpa.w #412,a4
    bgt.s open
lintel:
    cmpa.w #400,a3
    bge.s solid
open:
    moveq #0,d0
    bra.s done
solid:
    moveq #-1,d0
done:
    movem.l (sp)+,d0
    rts

| All wall and door responses in both $AB72 tables are $FF (intact).
| On a skipped diagonal obstacle keep the last point on the near side.
face:
    move.w d0,8(a0)
    move.w d2,12(a0)
    add.w d6,10(a0)
    jmp 0xaa6a
