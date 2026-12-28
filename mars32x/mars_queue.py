"""39t03 32X. Projected scene transfer, stable depth ordering and wall coverage."""

# $2126 replaces both JSRs and includes the old DMA wait/background at $212e.
# The list and all dispatch addresses remain untouched until the reply is ready.
# COMM4: $5333 idle, 1 request, 2 MD owns FB, 3 job, 4 reply, 5 reject, 0 release.
# COMM6: accepted packets (modulo 65536), initialized after the boot handshake.
QUEUE = """
    movem.l d0-d4/a0-a4,-(sp)
    lea 0xffff4fd8,a0
    move.l 0xffff4fd4,d0
    sub.l a0,d0
    cmpi.l #56,d0
    bcs.w local
    cmpi.l #576,d0
    bhi.w local
    lsr.w #2,d0
    lea 0xa15124,a4
    cmpi.w #0x5333,(a4)
    bne.w local
    move.w #1,(a4)
    move.w #2047,d2
grant:
    cmpi.w #2,(a4)
    dbeq d2,grant
    bne.w cancel
    btst #7,0xa15100
    bne.w cancel
    lea 0x850000,a1
    move.w d0,(a1)+
    subq.w #1,d0
    move.w d0,d4
    moveq #1,d3
    moveq #0,d1
pack:
    movea.l (a0)+,a3
    move.w a3,(a1)+
    move.w (a3),(a1)+
    cmp.w 2(a3),d3
    bne.s other
    move.w 42(a3),(a1)+
    dbra d4,pack
    bra.s post
other:
    move.w d1,(a1)+
    dbra d4,pack
post:
    move.w d0,-(sp)
    move.b #0x80,0xa15100
    move.w #3,(a4)
    bsr.w background
    move.w (sp)+,d0
    lea 0xa15124,a4
    move.w #4095,d2
ready:
    cmpi.w #3,(a4)
    dbne d2,ready
    cmpi.w #4,(a4)
    bne.w retry
    btst #7,0xa15100
    bne.w retry
    lea 0x850000,a1
    lea 0xffff4fd8,a0
    moveq #-1,d1
    move.l #0xb426,d3
unpack:
    move.w (a1)+,d1
    btst #0,d1
    beq.s keep
    subq.w #1,d1
    movea.l d1,a3
    move.l d3,4(a3)
keep:
    move.l d1,(a0)+
    dbra d0,unpack
    lea 0x850200,a1
    lea 0xffff40ce,a2
    .rept 96
    move.w (a1)+,(a2)+
    .endr
    addq.w #1,2(a4)
    move.w #0,(a4)
    movem.l (sp)+,d0-d4/a0-a4
    rts
retry:
    move.w #0,(a4)
    movem.l (sp)+,d0-d4/a0-a4
    jsr 0x3eb0
    jmp 0x3e3a
cancel:
    move.w #0,(a4)
local:
    movem.l (sp)+,d0-d4/a0-a4
    jsr 0x3eb0
    jsr 0x3e3a
background:
    tst.w 0xffff2240
    bne.s background
    jmp 0x2f4608
"""

# Master SH-2 owns the VDP whenever it is outside this transaction. It can
# service a packet from either VBlank polling loop, without a video-frame wait.
# r10-r14 stay live for the video code. Scratch is local to this CPU.
WORKER = """
worker:
    mov.l control,r1
    mov #0,r0
    mov.b r0,@r1
    mov #2,r0
    mov.w r0,@(4,r11)
get_job:
    mov.w @(4,r11),r0
    cmp/eq #2,r0
    bt get_job
    cmp/eq #3,r0
    bt begin_job
    bra release
    nop
begin_job:
    mov.l packet,r1
    mov.w @r1+,r2
    mov #1,r0
    cmp/ge r0,r2
    bf invalid
    mov #72,r0
    shll r0
    cmp/gt r0,r2
    bt invalid
    mov.l heads,r3
    mov #0,r0
    mov #64,r4
clear_heads:
    mov.l r0,@r3
    dt r4
    bf/s clear_heads
    add #4,r3
    mov.l packet,r8
    add r2,r8
    add r2,r8
    mov.l heads,r9
! Read the MD queue forward; insert before equal keys, traverse near first,
! then write the result backwards. This also preserves ties in the MD list.
read_item:
    mov.w @r1+,r4
    mov.w @r1+,r5
    mov.w @r1+,r6
    mov.l r4,@(8,r3)
    mov.l r5,@(4,r3)
    mov.l r6,@(12,r3)
    mov r5,r0
    cmp/pz r0
    bf negative
    shlr8 r0
    add #1,r0
    mov #63,r7
    cmp/hi r7,r0
    bf index
    bra index
    mov r7,r0
negative:
    mov #0,r0
index:
    shll2 r0
    add r9,r0
chain:
    mov.l @r0,r4
    tst r4,r4
    bt insert
    mov.l @(4,r4),r7
    cmp/ge r5,r7
    bt insert
    bra chain
    mov r4,r0
insert:
    mov.l r4,@r3
    mov.l r3,@r0
    dt r2
    bf/s read_item
    add #16,r3

    mov.l depth,r1
    mov r1,r2
    mov.l distant,r0
    mov #48,r3
clear_z:
    mov.l r0,@r2
    dt r3
    bf/s clear_z
    add #4,r2
    mov #64,r7
bucket:
    mov.l @r9+,r2
    tst r2,r2
    bt advance
node:
    mov.l @(8,r2),r3
    mov.l @(12,r2),r0
    extu.b r0,r4
    extu.w r0,r0
    shlr8 r0
    sub r0,r4
    mov #1,r5
    cmp/gt r5,r4
    bf emit
    add r1,r0
    mov r0,r5
    add r4,r5
    mov.l limit_z,r6
    cmp/hi r6,r5
    bt invalid
! $3e3a compares signed bytes. Width <= 1 is skipped. Right is exclusive.
    mov.l @(4,r2),r5
    shlr2 r5
    shlr2 r5
    shlr2 r5
    exts.b r5,r5
    add #1,r3
z_column:
    mov.b @r0,r6
    cmp/gt r6,r5
    bt covered
    mov.b r5,@r0
    mov.l @(8,r2),r3
covered:
    dt r4
    bf/s z_column
    add #1,r0
emit:
    mov.w r3,@-r8
    mov.l @r2,r2
    tst r2,r2
    bf node
advance:
    dt r7
    bf bucket
    mov.l outdepth,r8
    mov #96,r2
copy_z:
    mov.w @r1+,r0
    mov.w r0,@r8
    dt r2
    bf/s copy_z
    add #2,r8
    bra reply
    mov #4,r2
invalid:
    mov #5,r2
reply:
    mov.l control,r1
    mov #0,r0
    mov.b r0,@r1
    mov.w @(4,r11),r0
    cmp/eq #3,r0
    bf release
    mov r2,r0
    mov.w r0,@(4,r11)
wait_release:
    mov.w @(4,r11),r0
    tst r0,r0
    bf wait_release
release:
    mov.l control,r1
    mov #-128,r0
    mov.b r0,@r1
    mov.w idle,r0
    mov.w r0,@(4,r11)
    rts
    nop
    .balign 4
control: .long 0x20004000
packet: .long 0x24010000
outdepth: .long 0x24010200
heads: .long 0x06009000
depth: .long 0x06009a00
limit_z: .long 0x06009ac0
distant: .long 0x7f7f7f7f
idle: .word 0x5333
    .balign 4
"""
