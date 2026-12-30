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
