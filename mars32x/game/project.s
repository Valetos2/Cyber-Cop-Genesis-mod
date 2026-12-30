| Previous candidates predict *which* cells to calculate, never their
| coordinates on screen. Wait for the first candidate so the normal MD
| camera clamp next to masonry has already run. $11 is ignored by SH-2.
    .org 0xa00
world:
    btst #0,0xffff0f01
    bne.w stock
    cmpi.w #0x5333,port
    bne.w stock
    move.w #0x11,port
    jsr 0x3dd428
    cmpi.w #0x11,port
    beq.s empty
    move.w #0,port
    rts
empty:
    move.w #0x5333,port
    rts
stock:
    jmp 0x3dd428
predict:
    movem.l d0-d2/a0-a1,-(sp)
    lea port,a0
    move.w #1,(a0)
    move.w #2047,d2
pg:
    cmpi.w #2,(a0)
    dbeq d2,pg
    bne.s abort
    btst #7,0xa15100
    bne.s abort
    lea frame,a1
    move.w #-2,(a1)+
    move.w 2(a0),(a1)+
    move.w 0xffff260c,(a1)+
    move.l 0xffff2622,(a1)+
    move.w 0xffff2626,(a1)+
    move.w 0xffff0f1a,(a1)+
    move.b #0x80,0xa15100
    move.w #3,(a0)
    move.w #16383,d2
pw:
    cmpi.w #3,(a0)
    dbne d2,pw
    cmpi.w #4,(a0)
    bne.s abort
    btst #7,0xa15100
    bne.s abort
    move.w 2(a0),d0
    not.w d0
    cmp.w frame,d0
    bne.s abort
    movem.l (sp)+,d0-d2/a0-a1
    rts
abort:
    move.w #0,port
    movem.l (sp)+,d0-d2/a0-a1
    rts

    .org 0xb00
candidate:
    cmpi.w #0x11,port
    bne.s prepared
    bsr.w predict
prepared:
    cmpi.w #4,port
    bne.w miss
    move.w 8(a0),d0
    move.b 12(a0),d0
    move.b 80(a3),d1
    lsl.w #8,d1
    move.b 1(a3),d1
    move.b -80(a3),d2
    lsl.w #8,d2
    move.b -1(a3),d2
    lea 0x84e000,a1
    move.w (a1),d3
    cmpi.w #3060,d3
    bhi.s miss
    addq.w #6,(a1)+
    addq.l #2,a1
    adda.w d3,a1
    move.w d0,(a1)+
    move.w d1,(a1)+
    move.w d2,(a1)
    move.w d0,d3
    lsr.w #4,d3
    add.w d0,d3
    andi.w #511,d3
    lsl.w #6,d3
    lea 0x858000,a1
    adda.w d3,a1
    cmp.w (a1)+,d0
    bne.s miss
    cmp.w (a1)+,d1
    bne.s miss
    cmp.w (a1)+,d2
    bne.s miss
    tst.w (a1)+
    beq.s done
    movea.l 0xffff5724,a2
    cmpa.l #0xffff6bc8,a2
    bcc.s done
    movea.l 0xffff4fd4,a3
    move.l a2,(a3)+
    move.l a3,0xffff4fd4
    .rept 11
    move.l (a1)+,(a2)+
    .endr
    move.l a2,0xffff5724
    cmpa.l #0xffff6bc8,a2
    bcc.s done
    clr.w 2(a2)
done:
    rts
miss:
    jmp 0x3a8df4
