| 39t04, MD 0760. Only collect type-1 walls. Invoke the game's dispatcher
| for each other item including the long-distance, draw-only actor paths.
    .equ port,0xa15124
    .equ frame,0x850000
    .ifdef game41
    | The depth service writes through $850483. Keep both keys and
    | all 171 x 34 bytes of input beyond that, below the result.
    .equ projected,0x850500
    .equ painted,0x850520
    .equ commands,0x850600
    .equ valid41,0x43433431
    .else
    .equ commands,0x850100
    .endif
    .equ output,0x852000
    .equ raster,0x3f0e00
    .equ base,0x3f1000
    .text
dispatch_return:
    cmpi.l #base+returned-start,(sp)
    beq.s resume
    cmpa.l 0xffff4fd4,a1
    jmp 0xcf84
resume:
    rts

    .org base-raster
start:
    btst #0,0xffff0f01
    bne.w software
    tst.b 0xffff0107
    beq.w software
    move.l 0xffff4fd4,d0
    subi.l #0xffff4fd8,d0
    move.w d0,d1
    andi.w #3,d1
    bne.w software
    cmpi.l #684,d0
    bhi.w software
    cmpi.l #8,d0
    bcs.w software
    cmpi.w #0x5333,port
    bne.w software
    movem.l d0-d7/a0-a6,-(sp)
    lea port,a4
    move.w #1,(a4)
    move.w #2047,d2
grant:
    cmpi.w #2,(a4)
    dbeq d2,grant
    bne.w cancel
    btst #7,0xa15100
    bne.w cancel
    .ifdef game41
    bsr.w probe_paint
    tst.w d0
    bne.w cached
    .ifdef stats41
    addq.w #1,0xfffffa34
    .endif
    | An unusually large stream may overwrite the projection table.
    | Invalidate before granting the bus, including the timeout path.
    move.l projected,d7
    move.l d7,painted-4
    clr.l projected
    clr.l painted
    .endif
    lea commands,a1
    lea 0xffff4fd8,a2
    movea.l 0xffff4fd4,a3
    move.w 0xffff0f0c,d6
    moveq #1,d3
    moveq #0,d4
    move.l #0xe3b4,d5
    move.l #0xb426,d7
scan:
    movea.l (a2)+,a0
    move.w 2(a0),d0
    beq.s advance
    cmp.l 4(a0),d7
    beq.s advance
    cmp.w d0,d3
    bne.s actor
    cmp.l 4(a0),d5
    bne.s actor
    cmp.w (a0),d6
    ble.s advance
    move.w d4,(a1)+
    lea 8(a0),a0
    .rept 8
    move.l (a0)+,(a1)+
    .endr
    bra.s advance
actor:
    move.w a2,(a1)+
    move.w d0,(a1)+
advance:
    cmpa.l a3,a2
    bcs.s scan
    move.w #-1,(a1)
    lea frame,a1
    move.w #-1,(a1)+
    move.w port+2,(a1)+
    move.w 0xffff260c,(a1)+
    move.w 0xffff0f38,(a1)+
    move.w 0xffff0f1e,(a1)+
    move.w 0xffff0108,(a1)+
    move.w 0xffff0f16,(a1)+
    lea 0xffff284c,a0
    .rept 8
    move.l (a0)+,(a1)+
    .endr
    lea port,a4
    move.b #0x80,0xa15100
    move.w #3,(a4)
    move.w #16383,d2
wait:
    cmpi.w #3,(a4)
    dbne d2,wait
    cmpi.w #4,(a4)
    bne.w cancel
    btst #7,0xa15100
    bne.w cancel
    move.w 2(a4),d0
    not.w d0
    cmp.w frame,d0
    bne.w cancel
    .ifdef game41
    lea painted+4,a0
    lea frame+4,a1
    .rept 10
    move.l (a1)+,(a0)+
    .endr
    move.w (a1),(a0)+
    move.l 0xffff2622,(a0)+
    move.w 0xffff2626,(a0)
    move.l #valid41,painted
    lea output,a5
    bsr.w stream
    cmpi.w #4,port
    bne.s release_paint
    cmpa.l #0x858000,a5
    bhi.s release_paint
    move.l painted-4,projected
    bra.s release_paint
cached:
    .ifdef stats41
    addq.w #1,0xfffffa36
    .endif
    | MD retains the granted bank. SH-2 enters wait_release and can
    | still service ordinary sprite jobs in the middle of the stream.
    move.w #4,(a4)
    .endif
    lea output,a5
    bsr.s stream
release_paint:
    move.w #0,port
    movem.l (sp)+,d0-d7/a0-a6
    rts
stream:
    lea 0xffff8934,a3
chunk:
    move.w (a5)+,d1
    bmi.w special
    cmpi.w #0x4000,d1
    bhs.s solid
    lea (a3,d1.w),a2
    move.w (a5)+,d2
    jmp (tail,pc,d2.w)
    .rept 32
    move.l (a5)+,(a2)+
    .endr
tail:
    bra.s chunk
solid:
    subi.w #0x4000,d1
    lea (a3,d1.w),a2
    move.w (a5)+,d2
    move.l (a5)+,d3
    jmp (filled,pc,d2.w)
    .rept 32
    move.l d3,(a2)+
    .endr
filled:
    bra.w chunk
special:
    cmpi.w #0xc000,d1
    bhs.s callback
    andi.w #0x3fff,d1
    lea (a3,d1.w),a2
    move.l (a5)+,d2
    and.l d2,(a2)
    move.l (a5)+,d2
    or.l d2,(a2)
    bra.w chunk
callback:
    cmpi.w #-1,d1
    beq.s finish
    move.w (a5)+,d0
    ori.l #0xffff0000,d1
    .ifdef game05
    | Byte zero writes to the framebuffer can be transparent.
    move.w d1,d2
    andi.w #0x2000,d2
    move.w d2,0x84f100
    andi.w #0x5fff,d1
    .else
    bclr #15,d1
    .endif
    movea.l d1,a1
    movea.l -4(a1),a0
    move.l a5,-(sp)
    jsr 0x1a5000
returned:
    movea.l (sp)+,a5
    cmpi.w #4,port
    bne.s finish
    lea 0xffff8934,a3
    bra.w chunk
finish:
    rts
cancel:
    move.w #0,port
    movem.l (sp)+,d0-d7/a0-a6
software:
    jmp 0xcf78

| At E842, targeting, clipping, frame and palette selection have run.
| A large sprite may borrow the unused region below the wall packet.
    .org 0x800
sprite:
    cmpi.w #4,port
    bne.w standard
    .ifdef game05
    | Targeting and animation already ran. A subsequent opaque layer
    | will overwrite the entire viewport, including this sprite.
    tst.w 0x84f100
    bne.w finish
    .endif
    cmpi.w #192,8(a4)
    bhi.w standard
    cmpi.w #127,10(a4)
    bhi.w standard
    move.w 8(a4),d0
    mulu.w 10(a4),d0
    cmpi.l #512,d0
    bcs.w standard
    move.w 18(a0),d0
    cmpi.w #32,d0
    beq.s size
    cmpi.w #64,d0
    bne.w standard
size:
    cmpi.w #120,20(a0)
    bhi.w standard
    movem.l d0-d7/a0-a6,-(sp)
    lea 0x841000,a5
    move.w (a4),(a5)+
    move.w 2(a4),(a5)+
    move.l 8(a4),(a5)+
    move.l 18(a0),(a5)+
    .ifdef game05
    | Tag is the address of an immutable ROM column list. SH-2 checks
    | dimensions and its own copy of the tag, even after a bank switch.
    move.l 12(a4),d5
    move.l d5,(a5)+
    move.l d5,d6
    lsr.l #6,d6
    move.w d6,d4
    lsr.w #5,d4
    eor.w d4,d6
    andi.w #31,d6
    move.w d6,(a5)+
    lsl.w #2,d6
    lea 0x84f000,a1
    moveq #1,d7
    cmpi.l #0x400000,d5
    bhs.s upload
    cmp.l (a1,d6.w),d5
    bne.s upload
    moveq #0,d7
upload:
    move.w d7,(a5)+
    .endif
    lea 0xffff428e,a2
    move.w 8(a4),d1
    subq.w #1,d1
xmap:
    move.w (a2)+,(a5)+
    dbra d1,xmap
    lea 0xffff418e,a2
    move.w 10(a4),d1
ymap:
    move.w (a2)+,(a5)+
    dbra d1,ymap
    .ifdef game05
    tst.w d7
    beq.w submit
    .endif
    movea.l 12(a4),a1
    lsr.w #1,d0
    subq.w #1,d0
    move.w 20(a0),d3
    addq.w #2,d3
    lsr.w #1,d3
    .ifdef game05
    addq.w #1,d3
    add.w d3,d3
    neg.w d3
    .endif
column:
    movea.l (a1)+,a2
    move.w d3,d2
    move.w a2,d1
    andi.w #1,d1
    suba.w d1,a2
    move.w d1,(a5)+
    .ifdef game05
    jmp (tail05,pc,d2.w)
    .rept 62
    move.w (a2)+,(a5)+
    .endr
tail05:
    dbra d0,column
submit:
    .else
copy:
    move.w (a2)+,(a5)+
    dbra d2,copy
    dbra d0,column
    .endif
    lea port,a4
    move.b #0x80,0xa15100
    move.w #6,(a4)
    move.w #32767,d2
busy:
    cmpi.w #6,(a4)
    dbne d2,busy
    cmpi.w #4,(a4)
    bne.s lost_bus
    btst #7,0xa15100
    bne.s lost_bus
    tst.w 0x841000
    beq.s retry
    lea 0x843000,a5
    bsr.w stream
    movem.l (sp)+,d0-d7/a0-a6
    rts
lost_bus:
    | The current actor can finish locally. Stop consuming this frame's
    | stream if the bus has been lost, and do not replay actor side effects.
    move.w #0,port
retry:
    movem.l (sp)+,d0-d7/a0-a6
standard:
    lea 0xffff8934,a3
    jmp 0xe848
