| 39t04, MD 0760. Only collect type-1 walls. Invoke the game's dispatcher
| for each other item including the long-distance, draw-only actor paths.
    .equ port,0xa15124
    .equ frame,0x850000
    .equ commands,0x850100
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
    lea output,a5
    lea 0xffff8934,a3
chunk:
    move.w (a5)+,d1
    bmi.s special
    lea (a3,d1.w),a2
    move.w (a5)+,d2
    jmp (tail,pc,d2.w)
    .rept 32
    move.l (a5)+,(a2)+
    .endr
tail:
    bra.s chunk
special:
    cmpi.w #0xc000,d1
    bhs.s callback
    andi.w #0x3fff,d1
    lea (a3,d1.w),a2
    move.l (a5)+,d2
    and.l d2,(a2)
    move.l (a5)+,d2
    or.l d2,(a2)
    bra.s chunk
callback:
    cmpi.w #-1,d1
    beq.s finish
    move.w (a5)+,d0
    ori.l #0xffff0000,d1
    bclr #15,d1
    movea.l d1,a1
    movea.l -4(a1),a0
    move.l a5,-(sp)
    jsr 0x1a5000
returned:
    movea.l (sp)+,a5
    lea 0xffff8934,a3
    bra.w chunk
finish:
    move.w #0,port
    movem.l (sp)+,d0-d7/a0-a6
    rts
cancel:
    move.w #0,port
    movem.l (sp)+,d0-d7/a0-a6
software:
    jmp 0xcf78
