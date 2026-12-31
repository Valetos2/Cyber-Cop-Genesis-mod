"""68000 entry and spring-loaded language selector. Runs inside memorial36b."""
SELECTOR = """
.equ lang, 0xffff08a0
.equ active40, 0xffff08a2
.equ timer40, 0xffff08a4
.equ held40, 0xffff08a6
.equ latch40, 0xffff08a8
.equ fontready, 0xffff08aa
.equ intro, 0xffff0014
.equ blankpal, 0xffff28ac
.equ color, 0xffff28ea
.equ arrow, 0xffff28e8
.equ startrow, 0xe61c
.text
.globl entry
entry:
    clr.w intro
    clr.l lang
    clr.l timer40
    clr.l latch40
    clr.w 0xffff2240
    jmp 0x1f1a02
| All registers are already saved by memorial36b. Both planes, scroll
| tables, both palettes and the sprite list were reset by its prologue.
choose:
    lea choices(pc),a0
    move.w #128,d0
    move.w #0x500,d1
    jsr 0x2580
    lea names(pc),a0
    move.w #24,d0
    move.w #startrow,d1
    jsr 0x2580
    move.w #180,d6
    btst #6,0xa10001
    beq.s 1f
    move.w #150,d6
1:  move.w d6,timer40
    move.w #1,active40
    move.w #0xeee,color
    move.w #0x888,arrow
    bsr.w palette
    clr.w held40
wait40:
    jsr 0x2930
    jsr 0x53a8
    not.w d0
    move.w d0,d4
    andi.w #8,d4
    andi.w #0xf0,d0
    move.w held40,d5
    not.w d5
    move.w d0,held40
    and.w d0,d5
    cmp.w lang,d4
    beq.s unchanged
    move.w d4,lang
    move.w d6,timer40
    move.w #0x202b,d0
    moveq #0,d3
    tst.w d4
    beq.s 2f
    exg d0,d3
2:  move.w #startrow+6,d2
    jsr 0x35fe
    move.w d3,d0
    move.w #startrow+22,d2
    jsr 0x35fe
    tst.w d5
    bne.s accept
    bra.s wait40
unchanged:
    tst.w d5
    bne.s accept
    tst.w d4
    bne.s wait40
    subq.w #1,timer40
    bne.s wait40
accept:
    move.w #2,active40
    move.w held40,latch40
    moveq #6,d7
fade40:
    jsr 0x2930
    subi.w #0x222,color
    tst.w arrow
    beq.s 3f
    subi.w #0x222,arrow
3:  bsr.s palette
    dbra d7,fade40
    move.w #0x1000,d1
    move.w #0xe000,d2
    jsr 0x31b0
    clr.w active40
    clr.w timer40
    st intro
    tst.w latch40
    beq.s 4f
    clr.b intro
4:  lea 0x25601e,a0
    rts
palette:
    lea blankpal,a0
    jmp 0x2654
| A confirmation held into the memorial must not also skip it.
memorial_pad:
    jsr 0x53a8
    tst.w latch40
    beq.s 2f
    move.w d0,d1
    andi.w #0xf0,d1
    cmpi.w #0xf0,d1
    bne.s 1f
    clr.w latch40
    st intro
1:  ori.w #0xf0,d0
2:  rts
memorial_done:
    clr.w latch40
    st intro
    jmp 0x1612
names:
    .word 0x2005,0x200e,0x2007,0x202b,0,0,0,0,0x2028,0x2029,0x202a,0
choices:
    .incbin "choices.bin"
"""
