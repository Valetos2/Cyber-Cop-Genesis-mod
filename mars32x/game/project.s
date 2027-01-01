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
    .ifdef game41
    bne.w abort
    btst #7,0xa15100
    bne.w abort
    .else
    bne.s abort
    btst #7,0xa15100
    bne.s abort
    .endif
    .ifdef game41
    bsr.w probe_view
    tst.w d0
    bne.w reuse_view
    move.l 0x84e000,d1
    clr.l projected
    .endif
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
    .ifdef game41
    bsr.w accept_view
    .endif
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
    .ifdef game41
    | During a view hit SH stays at get_job (grant 2) until world
    | releases it. Keep the candidate history already in this bank.
    move.w port,d3
    cmpi.w #2,d3
    beq.s read_cell
    cmpi.w #4,d3
    bne.w miss
read_cell:
    .else
    cmpi.w #4,port
    bne.w miss
    .endif
    move.w 8(a0),d0
    move.b 12(a0),d0
    move.b 80(a3),d1
    lsl.w #8,d1
    move.b 1(a3),d1
    move.b -80(a3),d2
    lsl.w #8,d2
    move.b -1(a3),d2
    .ifdef game41
    cmpi.w #2,d3
    beq.s lookup
    .endif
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
lookup:
    move.w d0,d3
    lsr.w #4,d3
    add.w d0,d3
    andi.w #511,d3
    lsl.w #6,d3
    lea 0x858000,a1
    adda.w d3,a1
    .ifdef game41
    cmp.w (a1)+,d0
    bne.s stale
    cmp.w (a1)+,d1
    bne.s stale
    cmp.w (a1)+,d2
    bne.s stale
    .else
    cmp.w (a1)+,d0
    bne.s miss
    cmp.w (a1)+,d1
    bne.s miss
    cmp.w (a1)+,d2
    bne.s miss
    .endif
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

    .ifdef game41
stale:
    | A freshly computed table may have predicted another corridor.
    | Budget for occasional hash collisions, then refresh it next frame.
    subq.w #1,projected+14
    bne.s miss
    clr.l projected
    bra.s miss

    | Only reuse a completed projection with precisely the same inputs.
    | candidate still checks cell ID and the four current neighbours.
probe_view:
    lea projected,a1
    cmpi.l #valid41,(a1)+
    bne.s cold_view
    move.w 0xffff260c,d0
    cmp.w (a1)+,d0
    bne.s cold_view
    move.l 0xffff2622,d0
    cmp.l (a1)+,d0
    bne.s cold_view
    move.w 0xffff2626,d0
    cmp.w (a1)+,d0
    bne.s cold_view
    move.w 0xffff0f1a,d0
    cmp.w (a1),d0
    bne.s cold_view
    moveq #1,d0
    rts
cold_view:
    moveq #0,d0
    rts
reuse_view:
    .ifdef stats41
    addq.w #1,0xfffffa32
    .endif
    move.w #4,projected+14
    movem.l (sp)+,d0-d2/a0-a1
    rts
accept_view:
    .ifdef stats41
    addq.w #1,0xfffffa30
    .endif
    cmpi.w #0x5047,d1
    bne.s empty_view
    swap d1
    tst.w d1
    beq.s empty_view
    lea projected+4,a1
    move.w 0xffff260c,(a1)+
    move.l 0xffff2622,(a1)+
    move.w 0xffff2626,(a1)+
    move.w 0xffff0f1a,(a1)+
    move.w #4,(a1)
    move.l #valid41,projected
empty_view:
    rts

    | Validate exactly the words consumed by render(), excluding the
    | transaction serial. The skip rules must match bridge.s scan.
probe_paint:
    lea painted,a1
    cmpi.l #valid41,(a1)+
    bne.w repaint
    .irp addr,260c,0f38,0f1e,0108,0f16
    move.w 0xffff\addr,d0
    cmp.w (a1)+,d0
    bne.w repaint
    .endr
    lea 0xffff284c,a0
    .rept 8
    cmpm.l (a0)+,(a1)+
    bne.w repaint
    .endr
    lea 0xffff2622,a0
    cmpm.l (a0)+,(a1)+
    bne.w repaint
    cmpm.w (a0)+,(a1)+
    bne.w repaint
    lea commands,a1
    lea 0xffff4fd8,a2
    movea.l 0xffff4fd4,a3
    move.w 0xffff0f0c,d6
    moveq #1,d3
    move.l #0xe3b4,d5
    move.l #0xb426,d7
verify_entry:
    movea.l (a2)+,a0
    move.w 2(a0),d0
    beq.s next_entry
    cmp.l 4(a0),d7
    beq.s next_entry
    cmp.w d0,d3
    bne.s verify_actor
    cmp.l 4(a0),d5
    bne.s verify_actor
    cmp.w (a0),d6
    ble.s next_entry
    tst.w (a1)+
    bne.s repaint
    lea 8(a0),a0
    .rept 8
    cmpm.l (a0)+,(a1)+
    bne.s repaint
    .endr
    bra.s next_entry
verify_actor:
    move.w a2,d1
    cmp.w (a1)+,d1
    bne.s repaint
    cmp.w (a1)+,d0
    bne.s repaint
next_entry:
    cmpa.l a3,a2
    bcs.s verify_entry
    cmpi.w #-1,(a1)
    bne.s repaint
    moveq #1,d0
    rts
repaint:
    moveq #0,d0
    rts
    .endif
