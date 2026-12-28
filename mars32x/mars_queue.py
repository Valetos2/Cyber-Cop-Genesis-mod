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
    bne.w cancel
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
    move.w 2(a4),(a1)+
    subq.w #1,d0
    move.w d0,d4
    moveq #1,d3
pack:
    movea.l (a0)+,a3
    move.w (a3),(a1)+
    cmp.w 2(a3),d3
    bne.s other
    move.w a3,(a1)+
    move.w 42(a3),(a1)+
    dbra d4,pack
    bra.s post
other:
    move.w a3,d1
    addq.w #1,d1
    move.w d1,(a1)+
    move.w 14(a3),(a1)+
    move.w 22(a3),(a1)+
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
    move.w 2(a4),d2
    not.w d2
    cmp.w 0x850300,d2
    bne.w retry
    cmp.w 0x850302,d0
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
    lea 0xffff0c00,a2
    .rept 32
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
    jsr 0x3e3a
    bra.s no_memos
cancel:
    move.w #0,(a4)
local:
    movem.l (sp)+,d0-d4/a0-a4
    jsr 0x3eb0
    jsr 0x3e3a
    bsr.s no_memos
background:
    tst.w 0xffff2240
    bne.s background
    jmp 0x2f4608
no_memos:
    lea 0xffff0c00,a1
    moveq #0,d0
    .rept 16
    move.l d0,(a1)+
    .endr
    rts
"""

# $E9B0. In this caller the clipped X and width are each 0..192. Width
# is positive. Key by the actual clipped pair and exact z24 byte. Preserve
# A1, D0, D1, D2 and the flags the original routine would have returned.
SPRITES = """
    move.w (a4),d0
    move.w d0,d1
    andi.w #15,d1
    lsl.w #2,d1
    lea 0xffff0c00,a1
    adda.w d1,a1
    jsr 0x3bd4c8
    cmp.b (a1),d2
    bne.s miss
    cmp.b 1(a1),d0
    bne.s miss
    move.w 8(a4),d1
    cmp.b 2(a1),d1
    bne.s miss
    clr.w d1
    move.b 3(a1),d1
    lea 0xffff40cf,a1
    adda.w d0,a1
    adda.w 8(a4),a1
    move.w #-1,d0
    subq.w #1,d1
    bmi.s hidden
    clr.w d0
hidden:
    rts
miss:
    lea 0xffff40ce,a1
    adda.w d0,a1
    move.w 8(a4),d0
    move.w d0,d1
    jmp 0xe9ca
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
    mov.w @r1+,r4
    mov.w @(6,r11),r0
    cmp/eq r0,r4
    bf badsize
    mov #1,r0
    cmp/ge r0,r2
    bf badsize
    mov #72,r0
    shll r0
    cmp/gt r0,r2
    bf size_ok
badsize:
    bra invalid
    nop
size_ok:
    mov.l r2,@-r15
    mov.l r10,@-r15
    mov.l sprites,r10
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
    mov.w @r1+,r5
    mov.w @r1+,r4
    mov.w @r1+,r6
    mov r4,r0
    tst #1,r0
    bt wall
    add #-1,r4
    mov.w r5,@r10
    mov.w @r1+,r0
    mov.w r0,@(2,r10)
    mov r6,r0
    mov.w r0,@(4,r10)
    add #6,r10
    mov #0,r6
wall:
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
    bf range_ok
    mov.l @r15+,r10
    add #4,r15
    bra invalid
    nop
range_ok:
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
    mov.l memo,r2
    mov #0,r0
    mov #16,r3
empty_slots:
    mov.l r0,@r2
    dt r3
    bf/s empty_slots
    add #4,r2
    mov.l depth,r1
    mov.l sprites,r2
! Predict the clipped X interval of $E754. Other callers can use it
! only if the resulting X, W and Z match their actual parameters.
candidate:
    cmp/eq r10,r2
    bt send_slots
    mov.w @r2+,r3
    mov.w @r2+,r4
    mov.w @r2+,r5
    mov #4,r0
    cmp/ge r0,r4
    bf candidate
    mov r4,r6
    shlr r6
    sub r6,r5
    add r5,r4
    mov #96,r0
    shll r0
    cmp/hs r0,r4
    bt candidate
    cmp/pz r5
    bt clipped
    mov #0,r5
clipped:
    sub r5,r4
    cmp/pl r4
    bf candidate
    extu.w r3,r3
    shlr2 r3
    shlr2 r3
    shlr2 r3
    mov #126,r0
    cmp/gt r0,r3
    bf clamped
    mov r0,r3
clamped:
    mov r5,r0
    and #15,r0
    shll2 r0
    mov.l memo,r6
    add r0,r6
    mov.b r3,@r6
    mov r5,r0
    mov.b r0,@(1,r6)
    mov r4,r0
    mov.b r0,@(2,r6)
    add #1,r4
    add r1,r5
    mov #0,r7
! The original DBRA scans W+1 columns. A right edge reaching column 192
! goes through the 68000 routine, which can read the original extra byte.
sprite_z:
    mov.b @r5+,r0
    cmp/gt r3,r0
    bf blocked
    add #1,r7
blocked:
    dt r4
    bf sprite_z
    mov r7,r0
    bra candidate
    mov.b r0,@(3,r6)
send_slots:
    mov.l @r15+,r10
    mov.l memo,r1
    mov #32,r2
copy_slots:
    mov.w @r1+,r0
    mov.w r0,@r8
    dt r2
    bf/s copy_slots
    add #2,r8
    mov.w @(6,r11),r0
    not r0,r0
    mov.w r0,@r8
    mov.l @r15+,r0
    add #-1,r0
    mov.w r0,@(2,r8)
    mov.w @(2,r8),r0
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
memo: .long 0x06009b00
sprites: .long 0x06009c00
depth: .long 0x06009a00
limit_z: .long 0x06009ac0
distant: .long 0x7f7f7f7f
idle: .word 0x5333
    .balign 4
"""
