"""68000 changes on top of the exact 40t01 cartridge pair."""
CODE = """
.text
.globl entry
.equ language,0xffff08a0
.equ intro,0xffff0014
.equ view,0xffff26b8
.equ indicator,0xffff7dca
| Hardware boot falls through $380. Internal returns join at $386,
| including the main-menu timeout, death and the end credits.
entry:
    move.w #-1,language
    st 0xffff270c
    rts
select02:
    tst.w language
    bpl.s resume02
    clr.w language
    jmp 0x3eee8a
resume02:
    st intro
    lea 0x25601e,a0
    rts

| The original memorial has just transferred its portrait and name map.
| Use the same palette and text centre at x=104 for both languages.
memorial02:
    tst.w language
    bne.s russian02
    lea 0x257ede,a5
    jmp 0x1f1aa0
russian02:
    jsr 0x3ef120
    lea dedication(pc),a5
    move.w #0xe594,d3
    moveq #5,d7
    move.w #0x2000,d6
    jsr 0x3ef1f2
    lea name02(pc),a5
    move.w #0xe68c,d3
    moveq #13,d7
    move.w #0x2000,d6
    jsr 0x3ef1f2
    clr.w 0xffff08aa
    jmp 0x1f1aca
dedication:
    .incbin "dedication.bin"
name02:
    .incbin "name.bin"
.balign 2

| This is the upper half of the two-piece walker only. The stock
| blitter rejects heights below four. Pin the bottom of the small
| head to the first row above the projected torso. The shared scratch
| actor is expendable, the actual actor and its hit box stay intact.
head02:
    exg a0,a1
    move.l a1,-(sp)
    movea.l a1,a2
    move.w 24(a0),d0
    cmpi.w #4,d0
    bhs.s height_ok
    tst.w d0
    beq.s height_ok
    cmpi.w #0x80,d7
    blt.s height_ok
    move.w d0,-(sp)
    move.w #4,24(a0)
    lsr.w #1,d0
    addq.w #2,16(a0)
    sub.w d0,16(a0)
    jsr 0xe756
    move.w (sp)+,0xffff4f96
    jmp 0xe686
height_ok:
    jsr 0xe756
    jmp 0xe686

| The extended walker dispatches only $84..87 and $c4..c7 here.
| Keep the current frame and advance an unfinished closing animation
| exactly like the near path. Neither an open tile nor a lock is routed here.
door02:
    btst #0,d0
    bne.s move_door
    btst #1,d0
    beq.s normal_door
move_door:
    cmp.b (a3),d0
    bne.s normal_door
    subq.b #1,(a3)
normal_door:
    jmp 0xce9e

| $B1 means accepted in the elevator panel. Switching to other
| panels must never mute sound because of a stale tile number.
panel02:
    move.w d3,(a0)
    cmpi.w #0xb1,d3
    bne.s red
    clr.w 0xffff7d46
    jsr 0x1f0a10
red:
    st 0xffff2700
    rts
moving02:
    cmpi.l #0x8d42,view
    bne.s 1f
    cmpi.w #0xb1,indicator
1:  rts
sound02:
    bsr.s moving02
    beq.s quiet02
    tst.b 0xffff2711
    jmp 0x150de
quiet02:
    rts
pcm02:
    bsr.s moving02
    beq.s quiet02
    .if mars
    jmp 0x3eea60
    .else
    tst.w 0xffff7d2a
    jmp 0x155b8
    .endif
"""
