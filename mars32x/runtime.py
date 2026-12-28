"""MARS side of the paired cartridge build. Only the 68000 uses ROM after boot."""

import mars_queue

BUILD = '02'

# Executed only when the standard HUD has already saved all registers.
# Publish one atomic 16-bit value. Never wait for the coprocessors during play.
HUD = """
    move.w 0xffff0f04,0xa15128
    move.w 0xffff2798,d4
    jmp 0x2d8380
"""


def gate(start):
    return f"""
    move.w #0x2700,sr
    lea 0xa15100,a0
1:  cmpi.l #0x4d5f4f4b,0x20(a0)
    bne.s 1b
2:  cmpi.l #0x535f4f4b,0x24(a0)
    bne.s 2b
    bset #7,(a0)
    moveq #0,d0
    move.l d0,0x28(a0)
    move.l d0,0x2c(a0)
    move.l d0,0x20(a0)
    move.l d0,0x24(a0)
3:  cmpi.l #0x4d333258,0x20(a0)
    bne.s 3b
4:  cmpi.l #0x53333258,0x24(a0)
    bne.s 4b
    move.w #0,0x26(a0)
    move.b #1,7(a0)
    lea -2.w,sp
    jmp {start}
"""


# Each 72-entry table has a separate VRES vector. No cart accesses from SH-2
# after the initial data load, including the interrupt and glyph paths.
SH2 = r"""
    .text
    .macro table entry,stack,reset
    .rept 2
    .long 0x06000000+(\entry-vectors),\stack
    .endr
    .rept 66
    .long 0x06000000+(halt-vectors)
    .endr
    .long 0x06000000+(vint-vectors)
    .long 0x06000000+(\reset-vectors)
    .endm
vectors:
    table master,0x06040000,mreset
    table slave,0x0603f000,sreset
master:
    bra mstart
    nop
slave:
    bra sstart
    nop
mreset:
    mov.l comm,r1
    mov.l mok,r2
    mov.l r2,@r1
mstart:
    mov.l msp,r15
    mov.l comm,r11
    mov.l mtag,r2
    mov r11,r1
    bsr ready
    nop
    bra video
    nop
sreset:
    mov.l comm,r1
    mov.l sok,r2
    mov.l r2,@(4,r1)
sstart:
    mov.l ssp,r15
    mov.l comm,r11
    mov.l stag,r2
    mov r11,r1
    bsr ready
    add #4,r1
    bra meter
    nop
ready:
    mov.l clear,r3
    mov #0,r0
    mov.w r0,@r3
    mov.w r0,@r3
wait_md:
    mov.l @r1,r0
    tst r0,r0
    bf wait_md
    mov.l r2,@r1
    mov #13,r0
    shll2 r0
    shll2 r0
    ldc r0,sr
    rts
    nop
halt:
    sleep
    bra halt
    nop
    .balign 4
comm: .long 0x20004020
clear: .long 0x20004014
mtag: .long 0x4d333258
stag: .long 0x53333258
mok:  .long 0x4d5f4f4b
sok:  .long 0x535f4f4b
msp:  .long 0x06040000
ssp:  .long 0x0603f000

! Slave. A ring of 50/60 one-byte flags records the most recent second.
! COMM8 is the completed MD frame number. Slave counts V-INTs even when
! the Master has handed the VDP to the 68000. Reserve r1/r3/r8 for the ISR.
! COMM12 is zero if inactive, 99 while warming up, then frames per second.
vint:
    mov.w r8,@r3
    add #1,r8
    rte
    mov.w r8,@r1
meter:
    mov #0,r8
    mov r11,r1
    add #10,r1
    mov r11,r3
    add #-10,r3
    mov.w r8,@r3
    mov r11,r4
    add #-31,r4
    mov #8,r0
    mov.b r0,@r4
    mov #11,r0
    shll2 r0
    shll2 r0
    ldc r0,sr
    mov #0,r14
    mov #0,r12
    mov #0,r10
    mov.l ring,r7
next_tick:
    mov.w @(10,r11),r0
    cmp/eq r0,r14
    bt next_tick
    mov r0,r14
    mov.w @(14,r11),r0
    mov r0,r13
    tst r13,r13
    bt next_tick
    mov.w @(8,r11),r0
    mov #0,r4
    cmp/eq r12,r0
    bt no_change
    mov r0,r12
    mov #1,r4
    tst r10,r10
    bf active
    mov r7,r6
    mov r13,r5
    mov #0,r9
    mov #99,r0
    mov.w r0,@(12,r11)
active:
    mov #24,r10
    bra sample
    nop
no_change:
    tst r10,r10
    bt next_tick
    dt r10
    bf sample
    mov #0,r0
    mov.w r0,@(12,r11)
    bra next_tick
    nop
sample:
    tst r5,r5
    bt replace
    add #-1,r5
    bra store
    nop
replace:
    mov.b @r6,r2
    sub r2,r9
store:
    mov.b r4,@r6
    add r4,r9
    add #1,r6
    mov r6,r2
    sub r7,r2
    cmp/eq r13,r2
    bf nowrap
    mov r7,r6
nowrap:
    tst r5,r5
    bf next_tick
    mov r9,r0
    mov.w r0,@(12,r11)
    bra next_tick
    nop
    .balign 4
ring: .long 0x26008000

! Master. Palette mode uses one shared empty line and nine unique lines.
! Leave the 32X display off while the MD debug HUD is off.
video:
    mov.l vdp,r12
    mov.l fb,r13
    mov #0,r14
    mov #0,r10
    mov #0,r0
    mov.w r0,@r12
    mov.w @r12,r0
    cmp/pz r0
    bt pal
    bra rate
    mov #60,r0
pal:
    mov #50,r0
rate:
    mov.w r0,@(14,r11)
    mov.l cram,r1
    mova colors,r0
    mov #4,r2
copy_color:
    mov.w @r0+,r3
    mov.w r3,@r1
    dt r2
    bf/s copy_color
    add #2,r1
    bsr prepare
    nop
    mov.w @(10,r12),r0
    and #1,r0
    xor #1,r0
    mov.w r0,@(10,r12)
    mov r0,r3
switch_bank:
    mov.w @(10,r12),r0
    and #1,r0
    cmp/eq r3,r0
    bf switch_bank
    bsr prepare
    nop
next_vbl:
    mov.w @(4,r11),r0
    cmp/eq #1,r0
    bf poll_next_vbl
    bsr worker
    nop
poll_next_vbl:
    mov.w @(10,r12),r0
    cmp/pz r0
    bf next_vbl
enter_vbl:
    mov.w @(4,r11),r0
    cmp/eq #1,r0
    bf poll_enter_vbl
    bsr worker
    nop
poll_enter_vbl:
    mov.w @(10,r12),r0
    cmp/pz r0
    bt enter_vbl
    mov.w @(12,r11),r0
    cmp/eq r10,r0
    bt next_vbl
    mov r0,r10
    tst r0,r0
    bf show
    mov.w r0,@r12
    bra next_vbl
    nop
show:
    bsr paint
    nop
    mov.w @(10,r12),r0
    and #1,r0
    xor #1,r0
    mov.w r0,@(10,r12)
    mov #1,r0
    mov.w r0,@r12
    bra next_vbl
    nop
prepare:
    mov r13,r1
    mov.w clear_count,r2
    mov #0,r0
wipe:
    mov.l r0,@r1
    add #4,r1
    dt r2
    bf wipe
    mov r13,r1
    mov.w blank_line,r2
    mov.w rows,r3
line_table:
    mov.w r2,@r1
    add #2,r1
    dt r3
    bf line_table
    mov r13,r1
    add #32,r1
    mov.w stride,r4
    shlr r4
    mov #9,r3
badge_table:
    add r4,r2
    mov.w r2,@r1
    add #2,r1
    dt r3
    bf badge_table
    mov.l origin,r1
    mov.l ink,r2
    mov #9,r3
border:
    mov #16,r4
row:
    mov.l r2,@r1
    add #4,r1
    dt r4
    bf row
    mov.w stride,r4
    add r4,r1
    add #-64,r1
    dt r3
    bf border
    rts
    nop
    .balign 4
vdp:  .long 0x20004100
fb:   .long 0x24000000
cram: .long 0x20004200
ink:  .long 0x01010101
origin: .long 0x24000380
colors: .word 0,0xa0e2,0xf746,0xffff
stride: .word 320
rows:   .word 224
blank_line: .word 256
clear_count: .word 928

! 10 six-pixel cells. One pixel above and below, two at the sides.
paint:
    mov.l field,r8
    mova data,r0
    mov r0,r7
    add #10,r7
    mov r10,r5
    mov #0,r6
    mov #10,r1
    mov #99,r0
    cmp/eq r10,r0
    bt warm
tens:
    cmp/hs r1,r5
    bf convert
    add #-10,r5
    bra tens
    add #1,r6
convert:
    tst r6,r6
    bf digits
    bra digits
    mov #10,r6
warm:
    mov #11,r5
    mov #11,r6
digits:
    mov #0,r4
cell:
    mov r4,r0
    cmp/eq #4,r0
    bt first
    cmp/eq #5,r0
    bt second
    mova data,r0
    add r4,r0
    bra blit
    mov.b @r0,r1
first:
    bra blit
    mov r6,r1
second:
    mov r5,r1
blit:
    mov #42,r0
    mulu.w r0,r1
    sts macl,r1
    add r7,r1
    mov r8,r2
    mov #7,r3
    mov.w pitch,r9
glyph:
    mov.w @r1+,r0
    mov.w r0,@r2
    mov.w @r1+,r0
    mov.w r0,@(2,r2)
    mov.w @r1+,r0
    mov.w r0,@(4,r2)
    add r9,r2
    dt r3
    bf glyph
    add #6,r8
    add #1,r4
    mov #10,r0
    cmp/eq r0,r4
    bf cell
    rts
    nop
    .balign 4
field: .long 0x240004c2
pitch: .word 320
    .balign 4
data: .byte 12,13,14,10,10,10,10,15,16,17
"""


def glyphs():
    # Hand-set 5x7 type. The three first label cells use the cyan ink.
    shapes = [
        (14, 17, 19, 21, 25, 17, 14), (4, 12, 4, 4, 4, 4, 14),
        (14, 17, 1, 2, 4, 8, 31), (30, 1, 1, 14, 1, 1, 30),
        (2, 6, 10, 18, 31, 2, 2), (31, 16, 16, 30, 1, 1, 30),
        (14, 16, 16, 30, 17, 17, 14), (31, 1, 2, 4, 8, 8, 8),
        (14, 17, 17, 14, 17, 17, 14), (14, 17, 17, 15, 1, 1, 14),
        (0, 0, 0, 0, 0, 0, 0), (0, 0, 0, 31, 0, 0, 0),
        (30, 1, 1, 14, 1, 1, 30), (14, 17, 1, 2, 4, 8, 31),
        (17, 17, 10, 4, 10, 17, 17), (31, 16, 16, 30, 16, 16, 16),
        (30, 17, 17, 30, 16, 16, 16), (15, 16, 16, 14, 1, 1, 30),
    ]
    for i, shape in enumerate(shapes):
        ink = 2 if 12 <= i <= 14 else 3
        for line in shape:
            yield '.byte ' + ','.join(str(ink if line & mask else 1) for mask in (16,8,4,2,1,0))


SH2 += '\n'.join(glyphs()) + '\n.balign 4\n'
SH2 += mars_queue.WORKER
