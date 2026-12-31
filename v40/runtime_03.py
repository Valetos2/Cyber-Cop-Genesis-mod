"""MC68000 changes for both 40t03 targets. Addresses from 40t02."""
CODE = """
.text
.globl entry
.equ language,0xffff08a0
.equ card_guard,0xffff08b0
.equ scratch,0xffff8934
.equ font,0x4784c

| While waiting for the next pixel scroll the old VSRAM value still
| exposes row -1 at the top. Stage the new line one row earlier.
entry:
    mulu.w #128,d0
    subi.w #128,d0
    tst.w language
    beq.s 1f
    cmpa.l #0x4b186,a5
    blo.s 1f
    cmpa.l #0x4bfbe,a5
    bhs.s 1f
    subi.w #128,d0
1:  jmp 0xbe8

| Reuse the game's DMA buffer. This runs after all existing 40t01 overlays.
ready03:
    tst.w language
    beq.w ready_end
    movem.l d0-d1/a1-a2,-(sp)
    cmpa.l #0x51428,a0
    bne.s 1f
    cmpi.w #0x21e0,d2
    bne.w done03
    lea shopart,a1
    lea scratch+((0x70-40)*32),a2
    bsr.w copy3
    lea scratch+((0x8e-40)*32),a2
    bsr.w copy3
    lea scratch+((0xab-40)*32),a2
    moveq #31,d0
    bsr.w copy03
    bra.w done03
1:  cmpa.l #0x52428,a0
    bne.s 2f
    cmpi.w #2,0xffff0802
    bne.w done03
    | Two 6th tiles on the card are not blank in Russian. At the shop
    | they would remain visible to the left of the funds counter.
    move.w #0x61,scratch+0x23e
    move.w #0x61,scratch+0x2be
    bra.w done03
2:  cmpa.l #0x2adfd2,a0
    bne.s done03
    lea qrmap,a1
    lea scratch+0x100,a2
    moveq #63,d0
    bsr.s copy03
done03:
    movem.l (sp)+,d0-d1/a1-a2
ready_end:
    move.w d2,0xffff0016
    jmp 0x259a
copy3:
    moveq #23,d0
copy03:
    move.l (a1)+,(a2)+
    dbra d0,copy03
    rts
qr03:
    jsr 0x2580
    tst.w language
    beq.s 1f
    lea qrtiles,a0
    move.w #qrsize,d0
    move.w #0x3200,d1
    jsr 0x2580
1:  rts

| Banks for the new lift, code lock, airlock and bomb share the
| localized tile IDs. Weapon and computer graphics may reuse an ID.
panel03:
    movea.l 0xffff2282,a3
    tst.w language
    beq.s normal03
    cmpi.w #255,d0
    bhi.s normal03
    cmpa.l #0x183f2,a3
    beq.s test03
    cmpa.l #0x196000,a3
    beq.s test03
    cmpa.l #0x29a392,a3
    beq.s test03
    cmpa.l #0x2a2392,a3
    bne.s normal03
test03:
    move.l a2,-(sp)
    lea panelindex,a2
    tst.b (a2,d0.w)
    beq.s skip03
    moveq #0,d1
    move.b (a2,d0.w),d1
    lsl.w #7,d1
    lea paneltiles-128,a3
skip03:
    movea.l (sp)+,a2
normal03:
    adda.w d1,a3
    jmp 0x390c

| Copy seven lines into RAM. The terminal writes its current level
| over column 17 and separately fills/clears the three choices.
access03:
    lea 0xffff27a6,a2
    tst.w language
    beq.s 1f
    movem.l d0/a0/a2,-(sp)
    lea terminal,a0
    moveq #66,d0
2:  move.w (a0)+,(a2)+
    dbra d0,2b
    movem.l (sp)+,d0/a0/a2
1:  rts
access_font:
    lea 0x30716,a3
    tst.w language
    beq.s 1f
    lea font,a3
1:  rts
access_digit:
    subi.b #0x30,d0
    addi.b #27,d0
    tst.w language
    beq.s 1f
    addi.b #9,d0
1:  jmp 0x7e4a

| The first action that opened Create must not also activate Accept
| or Pass. Read the integrated mouse state and pad until released.
first03:
    move.w #3,0xffff2a38
    st card_guard
    rts
card03:
    jsr 0x1f116c
    tst.b card_guard
    beq.s 2f
    move.w d0,d1
    andi.w #0xf0,d1
    cmpi.w #0xf0,d1
    bne.s 1f
    tst.w 0xffff0200
    beq.s 3f
    move.w 0xffff023a,d1
    andi.w #9,d1
    bne.s 1f
3:  clr.b card_guard
1:  ori.w #0xfc,d0
    move.w #0x128,0xffff29ce
2:  jmp 0xf6aa

| The shop uses the existing dictionary. Each Russian HUD record
| has its own 12-byte field without the eligibility byte.
hud03:
    tst.w language
    beq.s 1f
    lea hudnames,a5
    adda.w d0,a5
    moveq #11,d7
    jmp 0xf9434
1:  jmp 0x3ef27e
clear03:
    move.w #14,d7
    move.w #0xe91e,d4
    tst.w language
    beq.s 1f
    move.w #16,d7
1:  jmp 0xf933e

| The segmented and shaded lift counters use half-tiles pointed to
| directly; these calls do not go through the panel renderer at $3900.
indicator03:
    add.w d2,d2
    add.w d2,d2
    movea.l (a1,d2.w),a3
    tst.w language
    beq.s 2f
    cmpa.l #0x1eaf2,a3
    bne.s 1f
    lea paneltiles+17*128,a3
    bra.s 2f
1:  cmpa.l #0x1ee32,a3
    bne.s 2f
    lea paneltiles+18*128+64,a3
2:  jmp 0x9a66

sleep03draw:
    tst.w language
    beq.s 2f
    cmpa.l #0xffff8be4,a1
    bne.s 1f
    suba.w #512,a1
    bra.s 2f
1:  cmpa.l #0xffffa9e4,a1
    bne.s 2f
    adda.w #512,a1
2:  jmp 0x3ef3ac

| Bottom-row visual cursor only. Keep the original three action
| coordinates for input, including vertical movement between rows.
password03:
    tst.w language
    beq.s 4f
    cmpi.w #0x128,0xffff29c8
    bne.s 4f
    move.w 0xffff29ce,-(sp)
    cmpi.w #0xd8,(sp)
    bne.s 1f
    move.w #0xde,0xffff29ce
    bra.s 3f
1:  cmpi.w #0x118,(sp)
    bne.s 2f
    move.w #0x126,0xffff29ce
    bra.s 3f
2:  move.w #0x18e,0xffff29ce
3:  jsr 0xf7b2
    move.w (sp)+,0xffff29ce
    rts
4:  jmp 0xf7b2

cheats03:
    move.w 0xffff0006,d4
    move.w d0,d1
    not.w d1
    and.w d1,d4
    move.w 0xffff0e9c,d1
    not.w d1
    move.w 0xffff018c,0xffff0e9c
    tst.w d4
    bne.s 1f
    tst.w 0xffff0200
    beq.s 1f
    tst.b 0xffff0192
    beq.s 1f
    cmpi.w #5,0xffff4416
    bhi.s 1f
    and.w 0xffff018c,d1
    andi.w #3,d1
    beq.s 1f
    andi.w #-4,0xffff0190
    moveq #8,d4
    btst #1,d1
    beq.s 1f
    moveq #4,d4
1:  tst.w d4
    jmp 0xf67ec

bevel03:
    tst.w language
    beq.s 1f
    move.l #ruframes,0xffff0018
    rts
1:  move.l #0x24716a,0xffff0018
    rts
.balign 2
ruframes:
    .incbin "frames.bin"
"""
