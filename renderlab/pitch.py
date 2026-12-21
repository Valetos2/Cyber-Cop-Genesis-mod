"""Rotate wall vertices about camera X with a 256 pixel focal length."""
from math import hypot


def code():
    # y increases upwards. Input screen coordinates already include pan p.
    # Let h=y-70. Perspective divide by the rotated depth cancels old Z:
    #   D = 256^2 + p^2 - p*h
    #   x' = 96 + (x-96)*256*hypot(256,p)/D, y' = 70 + h*256^2/D.
    # Clip before the singularity. Final viewport clipping is native $462A.
    return r"""
band:
 btst #0,mode+1
 beq.s stripe_native
 tst.w slope
 bne.s tilted
stripe_native:
 lea quad,a1
 jmp 0xf795a
tilt:
 btst #0,mode+1
 beq.s flat
 tst.w slope
 bne.s tilted
flat:
 jsr 0xe594
 move.w 0xffff2690,d3
 jmp 0xe4da
tilted:
 movem.l d0-d7/a0-a6,-(sp)
 lea quad,a0
 /* Native format is TL TR BL BR; walk the perimeter instead. */
 move.l 8(a0),d0
 move.l 12(a0),8(a0)
 move.l d0,12(a0)
 /* Preserve bottom vertex identities across the coarse Y cuts. */
 movea.l d0,a4
 movea.l 8(a0),a5
 moveq #4,d7
 /* Most faces need no clipping before the perspective divide. */
 moveq #0,d0
 .irp offset,2,6,10,14
 move.w \offset(a0),d0
 addi.w #96,d0
 cmpi.w #336,d0
 bhi.s preclip
 .endr
 bra.s project
preclip:
 lea tmp,a1
 moveq #-96,d6
 moveq #0,d5
 bsr cut
 tst.w d7
 beq done_wall
 lea tmp,a0
 lea quad,a1
 move.w #240,d6
 moveq #-1,d5
 bsr cut
 cmpi.w #3,d7
 blo done_wall
 /* Preclip may create new edges. Save the input for identification
  * of the original verticals before the viewport clip. */
 tst.b 0xffff0f26
 beq.s project
 move.b #2,0xffff0f26
 lea quad,a0
 lea tmp,a1
 move.w d7,d3
 subq.w #1,d3
1:
 move.l (a0)+,(a1)+
 dbra d3,1b
project:
 move.w slope,d5
 move.w d5,d4
 muls.w d4,d4
 addi.l #65536,d4
 move.w d5,d0
 addi.w #100,d0
 add.w d0,d0
 lea factors(pc),a0
 move.w (a0,d0.w),d6
 lea quad,a0
 move.w d7,d3
 subq.w #1,d3
vertex:
 move.w 2(a0),d1
 subi.w #70,d1
 move.w d1,d0
 muls.w d5,d0
 neg.l d0
 add.l d4,d0
 lsr.l #2,d0
 move.w (a0),d2
 subi.w #96,d2
 muls.w d6,d2
 divs.w d0,d2
 addi.w #96,d2
 muls.w #16384,d1
 divs.w d0,d1
 addi.w #70,d1
 /* The new rasterizer excludes the low endpoint. Convert the old
  * inclusive bottom sample into a boundary before viewport clipping.
  * Do not push an endpoint already at the bottom off the screen. */
 ble.s store
 cmpa.l (a0),a4
 beq.s lower
 cmpa.l (a0),a5
 bne.s store
lower:
 subq.w #1,d1
store:
 move.w d2,(a0)+
 move.w d1,(a0)+
 dbra d3,vertex
 lea quad,a0
 tst.b 0xffff0f26
 beq.s no_seams
 jsr 0x1ac000
no_seams:
 jsr 0x1aa000
 bmi.s done_wall
 cmpi.w #5,d7
 blo.s checked
 bsr.w compact
checked:
 cmpi.w #3,d7
 blo.s done_wall
 subq.w #1,d7
 move.w d7,0xffff2454
 jsr 0x1a3000
done_wall:
 movem.l (sp)+,d0-d7/a0-a6
 rts

/* Rounding to a viewport corner can create a zero-length edge.
 * The native scan converter stops early on these repeated vertices. */
compact:
 lea quad,a0
 movea.l a0,a1
 move.w d7,d0
 lsl.w #2,d0
 move.l -4(a0,d0.w),d1
 subq.w #1,d7
1:
 move.l (a0)+,d0
 cmp.l d1,d0
 beq.s 2f
 move.l d0,(a1)+
 move.l d0,d1
2:
 dbra d7,1b
 move.l a1,d7
 sub.l #quad,d7
 lsr.w #2,d7
 rts

/* Clip polygon A0 -> A1 at Y=D6. D5=0 retains Y>=limit, -1 Y<=limit.
 * D7 is vertex count. All scratch slots are local to the lab. */
cut:
 movea.l a1,a2
 move.w d7,d0
 lsl.w #2,d0
 lea -4(a0,d0.w),a3
 subq.w #1,d7
edge:
 move.w 2(a3),d0
 sub.w d6,d0
 move.w 2(a0),d1
 sub.w d6,d1
 move.w d0,d2
 eor.w d1,d2
 bpl.s keep
 move.w (a0),d2
 sub.w (a3),d2
 muls.w d0,d2
 sub.w d1,d0
 divs.w d0,d2
 add.w (a3),d2
 move.w d2,(a1)+
 move.w d6,(a1)+
keep:
 eor.w d5,d1
 bmi.s next
 move.l (a0),(a1)+
next:
 movea.l a0,a3
 addq.l #4,a0
 dbra d7,edge
 move.l a1,d7
 sub.l a2,d7
 lsr.w #2,d7
 rts
factors:
 .word """ + ','.join(str(round(64*hypot(256,p))) for p in range(-100,101)) + '\n'


def install_clip(r,assemble,jump):
    # Private copy: native clipper is PC relative. Only P1 uses this entry.
    # Shared vertical edges are visited in opposite directions. DIVS truncates
    # towards zero, so always use the high endpoint as the interpolation base.
    base = 0x1aa000
    assert set(r[base:base+0x200]) == {255}
    r[base:base+0x190] = r[0x462a:0x47ba]
    cross = base+0x4786-0x462a
    assert r[cross:cross+6].hex() == '380098423a01'
    raw,_ = assemble(base+0x190, f"""
 cmp.w d3,d1
 bge.s forward
 exg d0,d2
 exg d1,d3
 bsr.s forward
 exg d1,d3
 exg d0,d2
 rts
forward:
 move.w d0,d4
 sub.w d2,d4
 move.w d1,d5
 jmp {cross+6:#x}
""")
    r[base+0x190:base+0x190+len(raw)] = raw
    jump(r,cross,base+0x190)
