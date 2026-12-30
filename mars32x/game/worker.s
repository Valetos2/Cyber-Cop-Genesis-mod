! Entered only after a normal 02 bus grant, with the sentinel word
! instead of a 1..144 visibility count. Preserve the HUD's PR and r10-r14.
paint_job:
    sts.l pr,@-r15
    mov.l painter,r0
    jsr @r0
    nop
    lds.l @r15+,pr
    bra reply
    mov r0,r2
    .balign 4
painter: .long _draw_game
sprite_job:
    sts.l pr,@-r15
    mov.l scaler,r0
    jsr @r0
    nop
    lds.l @r15+,pr
    mov.l control,r1
    mov #0,r0
    mov.b r0,@r1
    mov.w @(4,r11),r0
    cmp/eq #6,r0
    bf release
    mov #4,r0
    mov.w r0,@(4,r11)
    bra wait_release
    nop
    .balign 4
scaler: .long _draw_sprite
