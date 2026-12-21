"""LAB06. Cheat IDs 4..9; mouse moved to 14, slider remains 10."""
import struct

START=0x1ab000

def install(r,assemble,jump):
    raw,sym=assemble(START,source)
    assert len(raw)<4096 and set(r[START:START+len(raw)])=={255}
    r[START:START+len(raw)]=raw
    def patch(p,old,new):
        a,b=bytes.fromhex(old),bytes.fromhex(new)
        assert r[p:p+len(a)]==a and len(a)==len(b),hex(p)
        r[p:p+len(a)]=b
    # Two stable rows before all mouse-dependent entries.
    patch(0x1f2a3a,'7406','7408')
    patch(0x185d44,'7407','7409')
    patch(0x185d50,'7408','740a')
    patch(0x185f46,'0c420006','0c420008')
    patch(0x1f1db4,'0c410006','0c410008')
    for p in (0x185f54,0x185f76,0x185f8e,0x185fac,0x185fc8,0x185fe0,0x185ffc):
        assert r[p:p+2]==b'\x36\x3c'
        r[p+2]+=2
    patch(0x186078,'69300003','6b300003')
    patch(0x1f1e30,'363cea0e','363cec0e')
    for p,k in [(0x1f1e1e,'front_draw'),(0x185ca4,'front_input'),
                (0x183b0a,'arrow'),(0x1f1f92,'pad'),(0x183c00,'mouse')]:
        jump(r,p,sym[k])
    for p in (0x183976,0x183ad8,0x183bca,0x183dd4,0x1f29d2):
        patch(p+2,'0009','000a')
    patch(0x1f1f72,'0006','0007')
    patch(0x183be2,'0048','0058')
    patch(0x183c60,'0009','000e')
    patch(0x183c68,'0008','0009')
    patch(0x18491c,'0009','000e')
    jump(r,0x183cb2,sym['click_cheat'])
    for p,label,expected in [(0x185c28,'front_stripe','0a3900ff'),(0x185ea8,'front_value','4a39ffff'),
                             (0xf70ac,'sleep_stripe','0a3900ff'),(0x183ca8,'mouse_stripe','4639ffff')]:
        assert r[p:p+4].hex()==expected
        jump(r,p,sym[label])
    for n,p in enumerate([0x1f1f24,0x1f1f34,0x1f1f44]):
        assert r[p-2:p]==b'\x41\xf9',hex(p)
        struct.pack_into('>I',r,p,sym['nav'+str(n)])

source="""
.equ mode,0xffff0f00
.equ dirty,0xffff0f08
.equ reach,0xffff0f0c
.equ flat,0xffff0f10
.equ pref,0xffff0f12
.equ sel,0xffff0119
front_draw:
 lea title(pc),a5
 move.w #0xe80e,d3
 moveq #7,d7
 bsr print
 lea tilt(pc),a5
 tst.b flat
 beq.s 1f
 lea pan(pc),a5
1:
 move.w #0xe834,d3
 moveq #3,d7
 bsr print
 lea range(pc),a5
 move.w #0xe90e,d3
 moveq #9,d7
 bsr print
 lea twenty(pc),a5
 cmpi.w #0x1000,pref
 bne.s 1f
 lea sixteen(pc),a5
1:
 cmpi.w #0x1800,pref
 bne.s 2f
 lea twentyfour(pc),a5
2:
 move.w #0xe934,d3
 moveq #1,d7
 bsr print
 jsr 0x185d30
 jmp 0x186014
print:
 move.w #0x2000,d6
 jmp 0xffbe
front_input:
 cmpi.w #6,d1
 beq.s front_mode
 cmpi.w #7,d1
 bne.s original
 move.w pref,reach
 bne.s 1f
 move.w #0x1400,reach
1:
 bsr change_range
 bra.s redraw
original:
 jmp 0x1f1d90
front_mode:
 eori.b #1,flat
redraw:
 jmp 0x185cfc

change_range:
 btst #2,d4
 bne.s decrease
 addi.w #0x400,reach
 cmpi.w #0x1800,reach
 bls.s commit
 move.w #0x1000,reach
 bra.s commit
decrease:
 subi.w #0x400,reach
 cmpi.w #0x1000,reach
 bhs.s commit
 move.w #0x1800,reach
commit:
 move.w reach,pref
 rts
arrow:
 moveq #0,d0
 move.b 0xffff022c,d0
 cmpi.w #15,d0
 bhs.s skip
 add.w d0,d0
 lea offsets(pc),a0
 move.w (a0,d0.w),d0
 jmp 0xf71ea
skip:
 rts
pad:
 cmpi.w #14,d0
 bne.s 1f
 moveq #9,d0
 bra.s native
1:
 cmpi.w #5,d0
 blo.s native
 beq.s psi
 cmpi.w #9,d0
 bhi.s options
 subq.w #1,d0
 bra.s native
psi:
 andi.w #0x7c,d4
 beq.s unchanged
 not.b 0xffff0f14
 jmp 0xf712c
options:
 cmpi.w #12,d0
 bhs.s extra
 cmpi.w #11,d0
 bne.s native
 jmp 0x1f1f9a
native:
 jmp 0x1838d4
extra:
 andi.w #0x7c,d4
 beq.s unchanged
 bsr.s change
 jmp 0xf712c
unchanged:
 jmp 0xf713c
change:
 cmpi.w #12,d0
 bne.s distance
 eori.w #1,mode
 move.w mode,d0
 not.w d0
 andi.w #1,d0
 move.b d0,flat
 rts
distance:
 tst.b dirty
 beq.w change_range
 rts
mouse:
 move.w 0xffff01a6,d1
 cmpi.w #120,d1
 bge.w slider
 cmpi.w #104,d1
 bge.s mouse_row
 subi.w #16,d1
 bmi.s next
 cmpi.w #84,d1
 bge.s next
 moveq #0,d2
 move.w d1,d2
 divu.w #12,d2
 move.w d2,d1
 swap d2
 cmpi.w #8,d2
 bhs.s skip_click
 cmpi.w #4,d1
 blo.s original_row
 addq.w #7,d1
 move.w 0xffff01a4,d2
 subi.w #72,d2
 cmpi.w #160,d2
 bhs.s next
 move.b d1,sel
 cmpi.w #11,d1
 bne.s render_click
 not.b 0xffff0856
 bra.s changed
render_click:
 move.w d1,d0
 moveq #0,d4
 bsr.w change
changed:
 jmp 0x183dfc
mouse_row:
 cmpi.w #112,d1
 bge.s skip_click
 tst.w 0xffff0226
 beq.s next
 moveq #14,d1
original_row:
 jmp 0x183c42
slider:
 jmp 0x183d6e
next:
 jmp 0x183dc4
skip_click:
 rts
click_cheat:
 cmpi.w #5,d1
 blo.s energy
 bhi.s later
 not.b 0xffff0f14
 bra.s changed
energy:
 jmp 0x183cba
later:
 subq.w #1,d1
 jmp 0x183cc4
offsets:
 .word -96,-48,0,48,480,544,608,672,736,800,320,96,144,192,256
nav0: .byte 13,0,1,2,3,11,12,13,4,5,6,7,8,9
nav1: .byte 14,0,1,2,3,11,12,13,14,4,5,6,7,8,9
nav2: .byte 15,0,1,2,3,11,12,13,14,10,4,5,6,7,8,9
title: .ascii "renderer"
range: .ascii "wall range"
tilt: .ascii "tilt"
pan: .ascii "pan "
sixteen: .ascii "16"
twenty: .ascii "20"
twentyfour: .ascii "24"
.even
/* Active-low, index 0 BOTH, 1 VERT, 2 HORZ, 3 OFF. */
stripe_index:
 moveq #0,d0
 move.b 0xffff0f16,d0
 add.b d0,d0
 add.b 0xffff0108,d0
 neg.b d0
 andi.w #3,d0
 rts
front_value:
 bsr.s stripe_index
 lsl.w #2,d0
 lea names(pc),a5
 adda.w d0,a5
 move.w #0xe634,d3
 moveq #3,d7
 bsr print
 jmp 0x185ee6
front_stripe:
 bsr.s cycle
 jmp 0x185cfc
sleep_stripe:
 bsr.s cycle
 jmp 0xf712c
mouse_stripe:
 bsr.s cycle_mouse
 jmp 0x183dfc
cycle_mouse:
 bsr stripe_index
 btst #1,d4
 bne.s prev
 bra.s next_style
cycle:
 bsr.s stripe_index
 btst #2,d4
 bne.s prev
next_style:
 addq.b #1,d0
 bra.s put
prev:
 subq.b #1,d0
put:
 btst #0,d0
 sne 0xffff0108
 btst #1,d0
 sne 0xffff0f16
 rts
names: .ascii "bothverthorzoff "
"""
