| Private test on MD. Blank H40 plane, no game code, pad 1 to COMM4.
.text
    move.w #0x2700,sr
    lea 0xc00004,a0
    move.w (a0),d0
    move.w #0x8004,(a0)
    move.w #0x8104,(a0)
    move.w #0x8c81,(a0)
    move.w #0x8700,(a0)
    move.l #0xc0000000,(a0)
    move.w #0,-4(a0)
    lea 0xa15120,a1
    move.b #0x40,0xa10009
    lea 0xa10003,a2
    move.b #0x40,(a2)
    move.w #0,4(a1)
    move.w #0x31,8(a1)
    moveq #-1,d2
wait_tick:
    cmp.w 2(a1),d2
    beq.s wait_tick
    move.w 2(a1),d2
    moveq #0,d1
    move.b (a2),d1
    move.b #0,(a2)
    andi.w #63,d1
    moveq #0,d0
    move.b (a2),d0
    move.b #0x40,(a2)
    andi.w #48,d0
    lsl.w #2,d0
    or.w d1,d0
    eori.w #255,d0
    move.w d0,4(a1)
    bra.s wait_tick
