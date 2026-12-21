"""One dark pixel per real vertical edge of wall 81 in the lab."""
BASE=0x1ac000

def install(r,assemble,jump):
    colors=r[0xe4aa:0xe4aa+38]
    assert set(colors)==set(range(2,7))
    # One page per shade and parity. 0 is transparent, 1 red; opaque
    # black on the lab world plane is 9. Never extend the wall silhouette
    # or brighten an already darker pixel where two faces overlap.
    table=bytearray()
    for shade in (9,2,3,4,5):
        for shift in (0,4):
            for byte in range(256):
                old=byte>>shift&15
                if 2<=old<=7 and (shade==9 or old>shade):
                    byte ^= (old^shade)<<shift
                table.append(byte)
    offsets=[512*(x//8)+(x&7)//2 for x in range(192)]
    raw,sym=assemble(BASE,code+' .byte '+','.join(str(2*(v-2)) for v in colors)+'\n'
                     +'columns: .word '+','.join(map(str,offsets))+'\npages:\n')
    raw=bytes(raw)+table
    assert sym['capture']==BASE and len(raw)<4096
    assert set(r[BASE:BASE+len(raw)])=={255}
    assert r[0xf33ae:0xf33b4].hex()=='4ef9000f032c'
    r[BASE:BASE+len(raw)]=raw
    jump(r,0xf33ae,sym['wall'])

code=r"""
.equ phase,0xffff0f26
.equ depth,0xffff0f27
.equ sides,0xffff0f28
.equ face,0xffff2458
.equ temp,0xffff0f40
/* A0=projected vertices, D7=count. Called only for base faces.
 * Save TL TR BL BR before viewport clipping invents fake edges. */
capture:
 cmpi.b #2,phase
 beq.s clipped
 lea sides,a1
 move.l (a0),(a1)
 move.l 4(a0),4(a1)
 move.l 12(a0),8(a1)
 move.l 8(a0),12(a1)
 bra.s captured
clipped:
 /* Select extrema of each vertical segment using its original X.
  * A preclip intersection on a horizontal/sloping edge is NOT a seam. */
 lea sides,a1
 bsr.s side
 addq.l #4,a1
 bsr.s side
captured:
 /* LAB06 uses an exclusive lower boundary, except at the viewport bottom. */
 lea sides,a1
 .irp off,10,14
 tst.w \off(a1)
 ble.s 1f
 addq.w #1,\off(a1)
1:
 .endr
 clr.b phase
 rts
side:
 move.w (a1),d2
 move.w #-32768,2(a1)
 move.w #32767,10(a1)
 move.w d7,d3
 subq.w #1,d3
 lea temp,a2
 movea.l a0,a3
1:
 cmp.w (a2),d2
 bne.s 4f
 move.w 2(a3),d0
 cmp.w 2(a1),d0
 ble.s 2f
 move.l (a3),(a1)
2:
 cmp.w 10(a1),d0
 bge.s 4f
 move.l (a3),8(a1)
4:
 addq.l #4,a2
 addq.l #4,a3
 dbra d3,1b
 rts

wall:
 tst.b 0xffff0f16
 bne.s plain
 cmpi.l #0xe3b4,4(a0)
 bne.s plain
 move.w d7,phase
 move.b phase,depth
 clr.b phase
 move.l face,sides
 move.l face+4,sides+4
 btst #0,0xffff0f01
 beq.s pan
 tst.w 0xffff01a8
 beq.s pan
 st phase
 jsr 0xf032c
 tst.b phase
 beq.s overlay
 clr.b phase
 rts
plain:
 jmp 0xf032c
pan:
 move.l face+8,sides+8
 move.l face+12,sides+12
 jsr 0xf032c
overlay:
 movem.l d0-d7/a0-a4,-(sp)
 moveq #0,d0
 move.b depth,d0
 cmpi.w #37,d0
 bls.s 1f
 moveq #37,d0
1:
 lea shades(pc),a4
 move.b (a4,d0.w),d0
 lsl.w #8,d0
 lea pages(pc),a4
 adda.w d0,a4
 lea columns(pc),a3
 lea sides,a0
 bsr.s edge
 addq.l #4,a0
 bsr.s edge
 movem.l (sp)+,d0-d7/a0-a4
 rts

/* D0,D1 top X,Y. D2,D3 bottom X,Y. Y increases upwards. */
edge:
 move.w 2(a0),d1
 bmi.s out
 move.w 10(a0),d3
 cmpi.w #127,d3
 bgt.s out
 move.w (a0),d0
 move.w 8(a0),d2
 cmp.w d0,d2
 bne.s slant
 cmpi.w #191,d0
 bhi.s out
 cmpi.w #127,d1
 ble.s 1f
 moveq #127,d1
1:
 tst.w d3
 bpl.s 2f
 moveq #0,d3
2:
 move.w d1,d5
 sub.w d3,d5
 bmi.s out
 bsr.w address
3:
 move.b (a1),d6
 move.b (a2,d6.w),(a1)
 addq.l #4,a1
 dbra d5,3b
out:
 rts

slant:
 /* Reject lines outside the screen rather than clamping X. */
 cmpi.w #191,d0
 ble.s 1f
 cmpi.w #191,d2
 bgt.s out
1:
 tst.w d0
 bpl.s 2f
 tst.w d2
 bmi.s out
2:
 move.w d1,d5
 sub.w d3,d5
 ble.s out
 addq.w #1,d5
 moveq #0,d4
 move.w d2,d4
 sub.w d0,d4
 bpl.s 3f
 neg.w d4
3:
 cmp.w d5,d4
 bhs.s out
 swap d4
 divu.w d5,d4
 andi.l #65535,d4
 moveq #1,d5
 cmpi.w #127,d1
 ble.s 4f
 move.w d1,d5
 subi.w #126,d5
 moveq #127,d1
4:
 mulu.w d4,d5
 cmp.w d0,d2
 bge.s 5f
 neg.l d4
 neg.l d5
5:
 swap d0
 clr.w d0
 cmpi.w #191,(a0)
 bne.s 6f
 not.w d0
6:
 add.l d5,d0
 tst.w d3
 bpl.s 7f
 moveq #0,d3
7:
 move.w d1,d5
 sub.w d3,d5
 bmi.s out
 /* One address calculation per equal-X run, not per pixel. */
run:
 swap d0
 cmpi.w #191,d0
 bhi.s outside
 bsr.s address
 move.w d0,d2
 swap d0
next:
 move.b (a1),d6
 move.b (a2,d6.w),(a1)
 addq.l #4,a1
 subq.w #1,d1
 subq.w #1,d5
 bmi.s end
 add.l d4,d0
 swap d0
 cmp.w d0,d2
 bne.s changed
 swap d0
 bra.s next
changed:
 swap d0
 bra.s run
outside:
 swap d0
 add.l d4,d0
 subq.w #1,d1
 dbra d5,run
end:
 rts

address:
 lea 0xffff8b30,a1
 move.w d1,d6
 lsl.w #2,d6
 suba.w d6,a1
 move.w d0,d6
 add.w d6,d6
 adda.w (a3,d6.w),a1
 moveq #0,d6
 movea.l a4,a2
 btst #0,d0
 bne.s odd
 lea 256(a4),a2
odd:
 rts
shades:
"""
