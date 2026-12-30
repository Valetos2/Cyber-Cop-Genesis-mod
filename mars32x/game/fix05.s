| MD 39t04 (0760) and 32X 04 (D83A). Shared 68000 fixes.
    .text
| d0=X, d1=Z, return a2=cell and CC=Z iff solid masonry. All callers
| check the map bounds before reading the tile or its neighbours.
cell:
    lsr.w #8,d0
    lsr.w #8,d1
    mulu.w #80,d1
    lea 0xffff3faa,a2
    suba.w d1,a2
    adda.w d0,a2
    cmpi.b #0x81,(a2)
    rts
    .org 0x40
| The native wall and actor checks can remove different components
| of a diagonal step. Validate the final sum, before camera bob ($AFB2).
step:
    movem.l d0-d2/d5-d7/a2,-(sp)
    move.w 8(a0),d0
    add.w d3,d0
    cmpi.w #20480,d0
    bhs.w apply
    move.w 12(a0),d1
    add.w d4,d1
    cmpi.w #12800,d1
    bhs.w apply
    bsr.w cell
    bne.w apply
    move.w 8(a0),d0
    move.w 12(a0),d1
    cmpi.w #20480,d0
    bhs.w cancel
    cmpi.w #12800,d1
    bhs.w cancel
    bsr.w cell
    bne.w cancel
| Already inside masonry, e.g. a legacy checkpoint. Permit escape
| through the nearest open face within the player's 64-unit radius.
    cmpi.w #1,d0
    blo.w cancel
    cmpi.w #78,d0
    bhi.w cancel
    cmpi.w #80,d1
    blo.w cancel
    cmpi.w #3840,d1
    bhi.w cancel
    moveq #0,d3
    moveq #0,d4
    moveq #65,d2
    moveq #0,d5
    move.b 9(a0),d5
    cmp.w d2,d5
    bhs.s east
    tst.b -1(a2)
    bne.s east
    move.w d5,d2
    moveq #-65,d3
    sub.w d5,d3
east:
    move.w #256,d6
    sub.w d5,d6
    cmp.w d2,d6
    bhs.s south
    tst.b 1(a2)
    bne.s south
    move.w d6,d2
    moveq #64,d3
    add.w d6,d3
south:
    move.b 13(a0),d5
    cmp.w d2,d5
    bhs.s north
    tst.b 80(a2)
    bne.s north
    move.w d5,d2
    moveq #0,d3
    moveq #-65,d4
    sub.w d5,d4
north:
    move.w #256,d6
    sub.w d5,d6
    cmp.w d2,d6
    bhs.s apply
    tst.b -80(a2)
    bne.s apply
    moveq #0,d3
    moveq #64,d4
    add.w d6,d4
    bra.s apply
cancel:
    moveq #0,d3
    moveq #0,d4
apply:
    movem.l (sp)+,d0-d2/d5-d7/a2
    add.w d3,8(a0)
    add.w d4,12(a0)
    rts

    .org 0x180
| $C948 has already checked the 512-unit delta on each axis.
| Walk at most four grid crossings, comparing the products instead
| of dividing. Actors, open doors and pickups are not masonry.
melee:
    movem.l d0-d7/a2,-(sp)
    move.w 8(a0),d0
    move.w 12(a0),d1
    cmpi.w #20480,d0
    bhs.w blocked
    cmpi.w #12800,d1
    bhs.w blocked
    bsr.w cell
    move.w 8(a1),d0
    move.w 12(a1),d1
    cmpi.w #20480,d0
    bhs.w blocked
    cmpi.w #12800,d1
    bhs.w blocked
    move.w d0,d7
    move.w d1,d6
    sub.w 8(a0),d7
    sub.w 12(a0),d6
    lsr.w #8,d0
    lsr.w #8,d1
    sub.b 8(a0),d0
    sub.b 12(a0),d1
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
    neg.b d0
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
    neg.b d1
times:
    mulu.w d6,d4
    mulu.w d7,d5
    andi.l #0xffff,d6
    andi.l #0xffff,d7
    lsl.l #8,d6
    lsl.l #8,d7
walk:
    tst.b d0
    bne.s canx
    tst.b d1
    beq.s hit
    bra.s crossz
canx:
    tst.b d1
    beq.s crossx
    cmp.l d5,d4
    bhi.s crossz
    blo.s crossx
| Exact corner. Block the gap between two touching solid tiles.
    cmpi.b #0x81,(a2,d2.w)
    bne.s diagonal
    cmpi.b #0x81,(a2,d3.w)
    beq.s blocked
diagonal:
    adda.w d2,a2
    subq.b #1,d0
    add.l d6,d4
crossz:
    adda.w d3,a2
    subq.b #1,d1
    add.l d7,d5
    bra.s solid
crossx:
    adda.w d2,a2
    subq.b #1,d0
    add.l d6,d4
solid:
    cmpi.b #0x81,(a2)
    bne.s walk
blocked:
    movem.l (sp)+,d0-d7/a2
    jmp 0xc978
hit:
    movem.l (sp)+,d0-d7/a2
    moveq #8,d4
    jsr 0xacfe
    jmp 0xc978

    .org 0x300
| After depth, before either rasterizer. A vertex at nonpositive
| depth inherits the game's dummy depth 100. Only adjust offscreen
| endpoints, using the visible endpoint and the vanishing point.
edges:
    btst #0,0xffff0f01
    bne.w original
    | For an ordinary eye height and horizon the short segment covers
    | the full viewport vertically. Neither contour can enter the view.
    cmpi.w #-32,0xffff0f1a
    blt.s inspect
    cmpi.w #32,0xffff0f1a
    bgt.s inspect
    cmpi.w #160,0xffff0f38
    blt.s inspect
    cmpi.w #352,0xffff0f38
    ble.w original
inspect:
    movem.l d0-d7/a0-a4,-(sp)
    lea 0xffff5728,a0
    movea.l 0xffff5724,a4
    cmpa.l #0xffff6bf4,a4
    bhi.w finish
next:
    cmpa.l a4,a0
    bcc.w finish
    cmpi.w #512,(a0)
    bhi.s advance
    cmpi.w #1,2(a0)
    bne.s advance
    lea 8(a0),a1
    moveq #0,d7
face:
    tst.w 6(a1)
    bmi.s skip
    lea 8(a1),a2
    cmpi.w #3,d7
    bne.s nowrap
    lea 8(a0),a2
nowrap:
    cmpi.w #100,6(a1)
    bne.s right
    tst.w (a1)
    bpl.s skip
    tst.w (a2)
    bmi.s skip
    moveq #-1,d6
    bsr.w fix
    bra.s skip
right:
    move.w 6(a2),d0
    andi.w #32767,d0
    cmpi.w #100,d0
    bne.s skip
    cmpi.w #192,(a2)
    blt.s skip
    cmpi.w #192,(a1)
    bge.s skip
    move.w #192,d6
    exg a1,a2
    bsr.w fix
    exg a1,a2
skip:
    lea 8(a1),a1
    addq.w #1,d7
    cmpi.w #4,d7
    bne.s face
advance:
    lea 44(a0),a0
    bra.w next
finish:
    movem.l (sp)+,d0-d7/a0-a4
original:
    clr.w 0xffff23b2
    jmp 0x3dcd46
fix:
    move.w 6(a2),d0
    andi.w #32767,d0
    cmpi.w #100,d0
    ble.w leave
    lea 0x11508,a3
    move.w 0xffff260c,d0
    andi.w #1022,d0
    adda.w d0,a3
    move.w (a3),d1
    move.w 256(a3),d2
    btst #0,d7
    beq.s along
    exg d1,d2
    neg.w d2
along:
    tst.w d1
    beq.s leave
    ext.l d2
    lsl.l #8,d2
    divs.w d1,d2
    bvs.s leave
    addi.w #96,d2
    bvs.s leave
    move.w (a2),d1
    sub.w d2,d1
    bvs.s leave
    beq.s leave
    move.w d6,d0
    sub.w d2,d0
    bvs.s leave
    move.w d0,d3
    eor.w d1,d3
    bmi.s leave
    move.w 0xffff0f1a,d5
    addi.w #70,d5
    move.w 4(a2),d3
    sub.w d5,d3
    muls.w d0,d3
    divs.w d1,d3
    bvs.s leave
    add.w d5,d3
    bvs.s leave
    move.w 2(a2),d4
    sub.w d5,d4
    muls.w d0,d4
    divs.w d1,d4
    bvs.s leave
    add.w d5,d4
    bvs.s leave
    cmp.w d4,d3
    ble.s leave
    move.w d6,(a1)
    move.w d4,2(a1)
    move.w d3,4(a1)
leave:
    rts
