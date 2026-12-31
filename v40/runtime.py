"""68000 hooks for 40t01. The game keeps using its own DMA staging area."""
RUNTIME = """
.equ logrow, 0xffff08ac
.equ stage, 0xffff08ae
.equ extfont, 0xb800
| All intercepted transfers still arrive in the standard buffer.
| A0 must advance exactly as if the original bytes had been copied.
dma40:
    movem.l d3/a2,-(sp)
    lea packed40,a2
1:  move.l (a2)+,d3
    beq.s 3f
    cmpa.l d3,a0
    beq.s 2f
    addq.l #4,a2
    bra.s 1b
2:  movea.l (a2),a1
    movem.l (sp)+,d3/a2
    move.l a2,-(sp)
    movea.l a1,a2
    lea 0xffff8934,a1
    jmp 0x34758
3:  movem.l (sp)+,d3/a2
    jmp 0x346d8

dma_ready40:
    tst.w lang
    beq.s ready
    movem.l d3-d5/a2-a3,-(sp)
    lea overlays40,a2
1:  move.l (a2)+,d3
    beq.s 5f
    cmpa.l d3,a0
    bne.s 2f
    cmp.w (a2),d2
    beq.s 3f
2:  addq.l #6,a2
    bra.s 1b
3:  movea.l 2(a2),a2
4:  move.w (a2)+,d3
    bmi.s 5f
    lea 0xffff8934,a3
    adda.w d3,a3
    move.w (a2)+,d4
6:  move.w (a2)+,(a3)+
    dbra d4,6b
    bra.s 4b
5:  movem.l (sp)+,d3-d5/a2-a3
ready:
    move.w d2,0xffff0016
    jmp 0x259a

| In the title and shop screens $b800..$bc7f is above the last pose,
| below the small portrait at $be00. Never write into a running 3D view.
font40:
    tst.w fontready
    bne.s 1f
    movem.l d0-d7/a0-a6,-(sp)
    lea ru_font,a0
    move.w #fontbytes,d0
    move.w #extfont,d1
    jsr 0x2580
    st fontready
    movem.l (sp)+,d0-d7/a0-a6
1:  rts

story40:
    clr.w logrow
    move.w #1,stage
    tst.w lang
    beq.s 1f
    clr.w fontready
    bsr.s font40
    pea story_data
    jmp 0xbbc
1:  pea 0x16712
    jmp 0xbbc

| Use a local copy of the complete original writer. Its DBRA returns
| to its own first instruction. 32X cannot cross a page at $10000.
text40:
    tst.w lang
    beq.w native40
    cmpa.l #story_data,a5
    blo.s lookup
    cmpa.l #story_end,a5
    bhs.s lookup
    addq.w #1,logrow
    bra.w draw40
lookup:
    movem.l d4/a0,-(sp)
    lea dictionary,a0
1:  move.l (a0)+,d4
    beq.s missing
    cmpa.l d4,a5
    beq.s found
    addq.l #8,a0
    bra.s 1b
missing:
    movem.l (sp)+,d4/a0
    bra.w native40
found:
    move.w (a0)+,d7
    add.w (a0)+,d3
    movea.l (a0),a5
    movem.l (sp)+,d4/a0
    bsr.w font40
draw40:
    moveq #0,d0
    move.b (a5)+,d0
    bmi.s ru40
    cmpi.b #32,d0
    beq.s space40
    cmpi.b #57,d0
    bhi.s latin40
    subi.w #21,d0
    bra.s put40
latin40:
    subi.w #96,d0
    bra.s put40
space40:
    moveq #0,d0
    bra.s put40
ru40:
    addi.w #(extfont/32-128),d0
put40:
    or.w d6,d0
    move.w d3,d2
    jsr 0x35fe
    addq.w #2,d3
    dbra d7,draw40
    rts
native40:
    .incbin "native.bin"

| Keep all 45 original records and their eligibility flags intact.
item40:
    lea 0x103f3,a5
    tst.w lang
    beq.s 1f
    lea itemnames,a5
1:  jmp 0xf9430
gap40:
    tst.w lang
    bne.s 1f
    move.b #32,(a0)+
1:  andi.l #255,d0
    rts
center40:
    tst.w lang
    beq.s 1f
    move.w #43,d3
    sub.w d7,d3
    andi.w #0xfffe,d3
    addi.w #0xe900,d3
1:  jmp 0xf948a
hudglyph40:
    moveq #0,d0
    move.b (a5)+,d0
    bmi.s 1f
    cmpi.b #32,d0
    jmp 0xf94a2
1:  subi.w #128,d0
    mulu.w #32,d0
    lea hudfont,a0
    jmp 0xf94ca

| Pose art loads up to $aac0. Static number overlays start at $b000.
card40:
    jsr 0x2580
    tst.w lang
    beq.s 1f
    lea measures,a0
    move.w #576,d0
    move.w #0xb000,d1
    jsr 0x2580
1:  jmp 0x3db0e4
name40:
    tst.w lang
    beq.s 1f
    moveq #0,d0
    move.w 0xffff2a38,d0
    mulu.w #288,d0
    lea namemaps,a2
    adda.l d0,a2
    suba.w #0x844,a2
1:  lea 0x844(a2),a0
    rts
measure40:
    lea 0xfaf4,a1
    tst.w lang
    beq.s 1f
    moveq #10,d7
    jsr 0xfada
    movem.l d0-d7/a0-a2,-(sp)
    move.w 0xffff2a38,d0
    mulu.w #14,d0
    lea measuremap,a2
    adda.w d0,a2
    move.w #0xea14,d3
    moveq #3,d4
    bsr.s write40
    move.w #0xea94,d3
    moveq #2,d4
    bsr.s write40
    movem.l (sp)+,d0-d7/a0-a2
    jmp 0x3db11a
1:  jmp 0x3db114
write40:
    move.w (a2)+,d0
    move.w d3,d2
    jsr 0x35fe
    addq.w #2,d3
    dbra d4,write40
    rts

| Screen 3 is a different clue on the Mission disk. Keep that clue intact.
scan40:
    tst.w lang
    beq.s 1f
    cmpa.l #0x7ddf4,a0
    blo.s 1f
    cmpa.l #0x80374,a0
    bhs.s 1f
    adda.l #scanbank-0x7ddf4,a0
1:  lea 0xffff8934,a1
    jmp 0x89e2
.balign 2
"""
