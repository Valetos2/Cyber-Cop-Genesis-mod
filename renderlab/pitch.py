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
 move.w d2,(a0)+
 muls.w #16384,d1
 divs.w d0,d1
 addi.w #70,d1
 move.w d1,(a0)+
 dbra d3,vertex
 lea quad,a0
 jsr 0x462a
 bmi.s done_wall
 cmpi.w #3,d7
 blo.s done_wall
 subq.w #1,d7
 move.w d7,0xffff2454
 jsr 0x1a3000
done_wall:
 movem.l (sp)+,d0-d7/a0-a6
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
