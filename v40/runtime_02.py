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

| Synchronize with the previous command, just like the normal update.
| Return with the bus still held, ready for the original unlock at $15388.
release02:
    jsr 0x15778
    sf 1(a6)
    st 3(a6)
    move.b #3,(a6)
    jmp 0x15388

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

# Z80, in the same local driver image as the robot PCM hook.
# Extend only the single-instrument command (3). Valid YM channels 0..5
# follow the original routine. Only the end-of-effect marker uses C=$FF.
# RST 08 and RST 10 wait on the YM ports just as in the original driver.
def fm_release():
    code=bytearray.fromhex('cb 79 ca 4b 0c')
    # Clear the command argument and slide, mark the pitch as consumed
    # (bit 6) so an instrument-only restore cannot retrigger the old effect.
    # Invalidate the instrument cache so the next voice loads its own rates.
    code+=bytes.fromhex('21 00 00 22 4a 0e 7d 32 5b 0e 26 40 22 4c 0e 3d 32 4e 0e')
    # Fast release on all four operators of channel 6, then key off.
    for register in (0x82,0x86,0x8a,0x8e):
        code+=bytes([0x3e,register])+bytes.fromhex('32 02 40 cf 3e 0f 32 03 40 d7')
    code+=bytes.fromhex('3e 28 32 00 40 cf 3e 06 32 01 40 d7 c9')
    assert len(code)<=0x80
    return bytes(code)
