| Dedicated 68000 transmitter for the G state benchmark.
| COMM6 is the commit word, COMM4/10/12/14 carry four payload words.
| Master acknowledges each record only after the last read.
wait_consumer:
    cmpi.w #0x4000,6(a1)
    bne.s wait_consumer
    moveq #0,d4
restart_state:
    move.w #7398,d3
next_state:
    move.w d3,4(a1)
    move.w #10006,10(a1)
    move.w #246,12(a1)
    move.w d4,14(a1)
    move.w #0x8000,6(a1)
    addq.w #1,d4
    lea actor_table(pc),a3
    moveq #0,d1
    move.w #STATE_COUNT-1,d2
next_actor:
    addq.w #1,d1
    move.w (a3)+,d0
    sub.w d3,d0
wait_previous:
    tst.w 6(a1)
    bne.s wait_previous
    move.w d0,4(a1)
    move.w (a3)+,10(a1)
    move.w (a3)+,12(a1)
    move.w (a3)+,14(a1)
    move.w d1,6(a1)
    dbra d2,next_actor
    addi.w #16,d3
wait_finished:
    tst.w 6(a1)
    bne.s wait_finished
    cmpi.w #14566,d3
    bls.s next_state
    bra.s restart_state
actor_table:
