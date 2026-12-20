"""38t13. Supply the original Atari ST ILGL using CYBER_ILGL."""
import os
import struct
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
import psi_graphics

START = 0x1f9400
SYMS = {}


def install(r):
    tiles, maps, bars = psi_graphics.make(r,os.environ.get('CYBER_ILGL','ILGL.bin'))
    with TemporaryDirectory() as td:
        def tool(n,*args,src=None):
            return subprocess.check_output(['m68k-linux-gnu-'+n,*args],input=src,text=True,cwd=td)
        for k,b in [('tiles',tiles),('maps',maps),('bars',bars)]:
            Path(td,k).write_bytes(b)
        tool('as','-m68000','--register-prefix-optional','-o','p.o','-',src=ASM)
        tool('ld','-Ttext',hex(START),'-e','psi_init','p.o','-o','p')
        tool('objcopy','-O','binary','-j','.text','p','raw')
        data = Path(td,'raw').read_bytes()
        SYMS.update({s[2]:int(s[0],16) for line in tool('nm','p').splitlines()
                     if len(s:=line.split())==3})
    assert START+len(data)<=0x200000 and set(r[START:START+len(data)])=={255}
    r[START:START+len(data)] = data

    # Fifth build cell grows to the left without overwriting adjacent strings.
    assert r[0x1f06e2:0x1f06f0] == bytes.fromhex('4bf900228210363ce8483e3c0003')
    struct.pack_into('>IHHHH', r, 0x1f06e4, SYMS['psi_version'], 0x363c, 0xe846, 0x3e3c, 4)

    def hook(p,n,expected,call=False):
        old = bytes.fromhex(expected)
        assert r[p:p+len(old)]==old, (hex(p),r[p:p+len(old)].hex())
        r[p:p+len(old)] = struct.pack('>HI',0x4eb9 if call else 0x4ef9,SYMS[n])+b'\x4e\x71'*((len(old)-6)//2)
    hook(0x4eb2,'psi_init','41f900038a9e')
    hook(0x184118,'psi_publish','4eb90018412a',True)
    hook(0x33f8,'psi_power','3839ffff2a26')
    hook(0x67d4,'psi_equip','3c05dc46dc45')
    hook(0x18306a,'psi_pad','4ef9000f6c6c')
    hook(0x183808,'psi_after','4eb900183e3e',True)
    hook(0x1f290e,'psi_start','0a3900ffffff270a')
    hook(0x6fb2,'psi_sleep','4ef9001f2ade')
    hook(0x2f80,'psi_finish','4ebae6904eba00f0')
    hook(0x183528,'psi_mouse','4eb9001f4974',True)


ASM = """
.text
.globl psi_init
.equ active,0xffff0890
.equ focus,active+1
.equ lower,active+2
.equ eyes,active+3
.equ shown,active+6
.equ lastbar,active+8
.equ human,0xffff26f3
.equ charge,0xffff2a34
.equ view,0xffff26b8
.equ inv,0xffff270a
.equ mouse,0xffff0200
.equ spr,0xffff29c8
.equ datareg,0xc00000
.equ ctrl,0xc00004

/* After stock sprite DMA. No per-click transfers of pattern data.
   World starts at A000, held mouse overlays end at D2BF, scroll at D800. */
psi_init:
    clr.l active
    clr.l active+4
    lea psi_tiles,a0
    move.w #111*32,d0
    move.w #0x9220,d1
    jsr 0x2580
    lea psi_tiles+111*32,a0
    move.w #psi_tiles_end-psi_tiles-111*32,d0
    move.w #0xd300,d1
    jsr 0x2580
    lea 0x38a9e,a0
    jmp 0x4eb8

psi_power:
    tst.b active
    bne.s psi_skip
    move.w 0xffff2a26,d4
    jmp 0x33fe
psi_equip:
    tst.b active
    bne.s psi_skip
    move.w d5,d6
    add.w d6,d6
    add.w d5,d6
    jmp 0x67da
psi_skip:
    rts

/* Publish after the engine has drained deferred tile writes.
   shown=0 means normal Equipment, else 1..54. */
psi_publish:
    jsr 0x18412a
    tst.w 0xffff0274
    beq.w psi_skip
    tst.w 0xffff2240
    bne.w psi_skip
    tst.b active
    bne.s psi_draw
    tst.w shown
    beq.s psi_skip
    clr.w shown
    lea 0x38ade,a0
    moveq #112,d5
    bsr.w psi_rows
    jsr 0x6738
    lea 0x3440,a1
    jmp 0x33f8

psi_draw:
    moveq #0,d0
    move.b eyes,d0
    mulu #9,d0
    moveq #0,d1
    move.b eyes+1,d1
    mulu #3,d1
    add.w d1,d0
    move.b eyes+2,d1
    add.w d1,d0
    move.w charge,d4
    cmpi.w #32,d4
    bls.s psi_bound
    moveq #32,d4
psi_bound:
    cmpi.w #30,d4
    bhs.s psi_bright
    addi.w #27,d0
psi_bright:
    addq.w #1,d0
    cmp.w shown,d0
    beq.s psi_meter
    move.w d0,shown
    subq.w #1,d0
    mulu #288,d0
    lea psi_maps,a0
    adda.w d0,a0
    moveq #0,d5
    bsr.s psi_rows
    move.w #-1,lastbar
psi_meter:
    cmp.w lastbar,d4
    beq.s psi_done
    move.w d4,lastbar
    lsl.w #3,d4
    lea psi_bars,a0
    adda.w d4,a0
    move.w #0x8f02,ctrl
    move.l #0x69440003,ctrl
    move.l (a0)+,datareg
    move.l (a0)+,datareg
psi_done:
    rts
psi_rows:
    move.w #0x8f02,ctrl
    move.l #0x60400003,d1
    moveq #17,d7
    lea datareg,a6
psi_row:
    move.l d1,4(a6)
    move.l (a0)+,(a6)
    move.l (a0)+,(a6)
    move.l (a0)+,(a6)
    move.l (a0)+,(a6)
    adda.w d5,a0
    addi.l #0x00800000,d1
    dbra d7,psi_row
    rts


/* Do not repoint $202A: modal lists and hotkeys retain the native node.
   Head=1, top=2, left=3, right=4, confirm=5. */
psi_pad:
    tst.w mouse
    bne.w psi_native
    tst.b human
    beq.w psi_native
    cmpi.l #0x2106,view
    bne.w psi_native
    move.w 0xffff0004,d0
    not.w d0
    and.w 0xffff0006,d0
    tst.b focus
    bne.s psi_keys
    /* Never swallow release of the native hold-to-repair button. */
    btst #4,0xffff0007
    beq.w psi_native
    btst #4,0xffff0005
    beq.w psi_native
    btst #0,d0
    beq.w psi_native
    move.b #1,focus
    rts
psi_keys:
    btst #4,d0
    beq.s psi_dir
    cmpi.b #1,focus
    beq.w psi_open
    moveq #0,d0
    move.b focus,d0
    subq.w #2,d0
    bra.w psi_pick
psi_dir:
    cmpi.b #1,focus
    bne.s psi_in
    btst #1,d0
    bne.w psi_reset
    rts
psi_in:
    move.b focus,d1
    btst #0,d0
    beq.s psi_down
    cmpi.b #5,d1
    beq.s psi_back
    move.b #2,focus
    rts
psi_back:
    move.b lower,focus
    rts
psi_down:
    btst #1,d0
    beq.s psi_side
    cmpi.b #2,d1
    beq.s psi_left
    cmpi.b #5,d1
    beq.s psi_end
    move.b d1,lower
    move.b #5,focus
    rts
psi_side:
    cmpi.b #3,d1
    bne.s psi_right
    btst #3,d0
    beq.s psi_end
    move.b #4,focus
    rts
psi_right:
    cmpi.b #4,d1
    bne.s psi_end
    btst #2,d0
    beq.s psi_end
psi_left:
    move.b #3,focus
psi_end:
    rts
psi_native:
    jmp 0xf6c6c

psi_mouse:
    tst.l 0xffff01b0
    bne.w psi_old
    move.w 0xffff01a4,d0
    move.w 0xffff01a6,d1
    cmpi.l #0x2106,view
    bne.s psi_blocked
    tst.b human
    beq.s psi_old
    cmpi.w #23,d0
    blo.s psi_old
    cmpi.w #33,d0
    bhs.s psi_check
    cmpi.w #15,d1
    blo.s psi_old
    cmpi.w #25,d1
    bhs.s psi_old
    tst.b active
    bne.s psi_off
    bsr.w psi_open
    bra.s psi_none
psi_off:
    bsr.w psi_reset
    bra.s psi_none
psi_check:
    tst.b active
    beq.s psi_old
    /* Indexed by the same order as the five pad targets. */
    lea psi_boxes(pc),a0
    moveq #0,d2
psi_hit:
    cmp.w (a0),d0
    blo.s psi_next
    cmp.w 2(a0),d0
    bhs.s psi_next
    cmp.w 4(a0),d1
    blo.s psi_next
    cmp.w 6(a0),d1
    blo.s psi_action
psi_next:
    addq.l #8,a0
    addq.w #1,d2
    cmpi.w #4,d2
    blo.s psi_hit
    bra.s psi_none
psi_blocked:
    tst.b active
    bne.s psi_none
psi_old:
    jmp 0x1f4974
psi_action:
    move.w d2,d0
    bsr.s psi_pick
psi_none:
    moveq #0,d0
    rts
psi_boxes:
    .word 272,304,32,48
    .word 272,288,48,64
    .word 288,304,48,64
    .word 274,309,108,125

psi_open:
    move.l #0x03000000,lower
    move.b #2,focus
    st active
    rts
psi_reset:
    clr.w active
    clr.l lower
    rts
psi_pick:
    cmpi.w #3,d0
    beq.s psi_confirm
    lea eyes,a0
    /* Publish one valid state atomically: VBlank can interrupt here. */
    move.b (a0,d0.w),d1
    addq.b #1,d1
    cmpi.b #3,d1
    blo.s psi_done_eye
    moveq #0,d1
psi_done_eye:
    move.b d1,(a0,d0.w)
    rts
psi_confirm:
    cmpi.w #30,charge
    blo.s psi_denied
    moveq #0,d0
    lea eyes+3,a0
    moveq #2,d1
psi_code:
    move.b -(a0),d2
    beq.s psi_reset
    subq.b #1,d2
    add.w d0,d0
    or.b d2,d0
    dbra d1,psi_code
    bsr.s psi_reset
    lsl.w #2,d0
    lea 0x6a34,a0
    movea.l (a0,d0.w),a0
    /* Eye already emits Test 18. Do not double-trigger the driver. */
    cmpi.w #28,d0
    beq.s psi_eye
    jsr (a0)
    moveq #0x2f,d0
    bra.s psi_sound
psi_eye:
    jmp (a0)
psi_denied:
    moveq #0x35,d0
psi_sound:
    move.w d0,0xffff7d1c
    clr.w 0xffff7d1e
    jmp 0x150d8


psi_start:
    cmpi.l #0x2106,view
    bne.s psi_toggle
    tst.b active
    beq.s psi_head_exit
    /* Start closes both layers. Do not rely on the current inventory byte
       after a hotkey; preserve the normal modal Start path above. */
    bsr.w psi_reset
    clr.b inv
    jmp 0xf6d50
psi_head_exit:
    clr.b focus
psi_toggle:
    eori.b #0xff,inv
    jmp 0xf6d50
psi_sleep:
    bsr.w psi_reset
    jmp 0x1f2ade
psi_finish:
    bsr.w psi_reset
    jsr 0x1612
    jsr 0x3076
    jmp 0x2f88

psi_after:
    jsr 0x183e3e
    tst.b focus
    beq.s psi_done_pad
    tst.b human
    beq.w psi_reset
    cmpi.l #0x7070,view
    beq.w psi_reset
    cmpi.l #0x2106,view
    bne.s psi_leave_head
    tst.w mouse
    bne.s psi_leave_head
    tst.b active
    beq.s psi_test_inv
    st inv
psi_test_inv:
    tst.b inv
    beq.w psi_reset
    lea psi_xy(pc),a0
    moveq #0,d0
    move.b focus,d0
    subq.w #1,d0
    lsl.w #2,d0
    adda.w d0,a0
    move.w (a0)+,spr+6
    move.w (a0),spr
    move.b #9,spr+2
    move.w 0xffff29c4,d0
    addi.w #20,d0
    move.w d0,spr+4
psi_done_pad:
    rts
psi_leave_head:
    tst.b active
    beq.w psi_reset
    rts
psi_xy:
    .word 146,146,406,167,398,183,414,183,412,245
psi_version:
    .ascii "38t13"
    .balign 2
psi_tiles:
    .incbin "tiles"
psi_tiles_end:
psi_maps:
    .incbin "maps"
psi_bars:
    .incbin "bars"
"""
