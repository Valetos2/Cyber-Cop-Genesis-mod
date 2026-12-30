| SFX mute, busy and distance gates at $150D8 have already run.
| Preserve the native sequencer for messages outside the captured bank.
    .text
sound:
    move.w d0,-(sp)
    move.w 0xffff7d1c,d0
    cmpi.w #36,d0
    bcs.s stock
    cmpi.w #53,d0
    bhi.s stock
    cmpi.w #52,d0
    beq.s stock
    clr.b 0xffff0804
    bsr.s post
    move.w (sp)+,d0
    rts
stock:
    jmp 0x15102
post:
    move.w d1,-(sp)
    move.w 0xa15122,d1
    addi.w #0x0100,d1
    move.b d0,d1
    move.w d1,0xa15122
    move.w (sp)+,d1
    rts
    .org 0x60
pcm:
    tst.w 0xffff7d2a
    bne.s done
    cmpi.w #0x1c00,d0
    beq.s step
    cmpi.w #0x1e00,d0
    bne.s original
    st 0xffff0804
    moveq #55,d0
    bra.s post
step:
    clr.b 0xffff0804
    moveq #54,d0
    bra.s post
original:
    jmp 0x155ba
done:
    rts
    .org 0xa0
stop:
    tst.b 0xffff0804
    beq.s done
    clr.b 0xffff0804
    move.w d0,-(sp)
    moveq #56,d0
    bsr.w post
    move.w (sp)+,d0
    rts
