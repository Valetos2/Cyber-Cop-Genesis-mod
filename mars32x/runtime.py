"""MARS side of the paired cartridge build. Only the 68000 uses ROM after boot."""

BUILD = '01'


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
    move.l d0,0x20(a0)
    move.l d0,0x24(a0)
3:  cmpi.l #0x4d333258,0x20(a0)
    bne.s 3b
4:  cmpi.l #0x53333258,0x24(a0)
    bne.s 4b
    move.b #1,7(a0)
    lea -2.w,sp
    jmp {start}
"""


SH2 = """
    .text
    .macro table entry,stack
    .rept 2
    .long 0x06000000+(\\entry-vbr),\\stack
    .endr
    .rept 68
    .long 0x06000000+(halt-vbr)
    .endr
    .endm
vbr:
    table master,0x06040000
    table slave,0x0603f000
master:
    bra mstart
    nop
slave:
    bra sstart
    nop
mstart:
    mov.l comm,r1
    mov.l mtag,r2
    bra wait
    nop
sstart:
    mov.l comm,r1
    mov.l stag,r2
    add #4,r1
wait:
    mov.l @r1,r0
    tst r0,r0
    bf wait
    mov.l r2,@r1
halt:
    sleep
    bra halt
    nop
    .balign 4
comm: .long 0x20004020
mtag: .long 0x4d333258
stag: .long 0x53333258
"""
