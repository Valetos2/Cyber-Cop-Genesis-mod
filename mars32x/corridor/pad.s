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
    .ifdef SEND_G_CAMERA
    | One forward pass from the MD, with a subsequent repeat.
    | Publish X and Z first. High bit and yaw are the final commit.
    | The SH reads the two coordinates before it acknowledges the slot.
restart_camera:
    move.w #7398,d3
send_camera:
    tst.w 6(a1)
    bne.s send_camera
    move.w d3,12(a1)
    move.w #10006,14(a1)
    move.w #0x80f6,6(a1)
    addi.w #16,d3
    cmpi.w #14566,d3
    bls.s send_camera
    bra.s restart_camera
    .endif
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
    .ifdef STAMP_PAD
    move.w d2,d1
    lsl.w #8,d1
    or.w d1,d0
    .endif
    move.w d0,4(a1)
    bra.s wait_tick
