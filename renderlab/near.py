"""LAB05. Keep only the render camera clear of live masonry."""
def install(r,assemble,jump):
    # Restore before the player callback computes the NEXT camera ($AFB2).
    assert r[0x3b7c:0x3b82].hex()=='4ef9001a5024'
    assert r[0xb468:0xb46e].hex()=='41f9ffff4412'
    assert r[0xe498:0xe49e].hex()=='4ef9000f3300'
    assert r[0xf33ae:0xf33b4].hex()=='4ef9000f032c'
    addr=0x1aa200
    raw,sym=assemble(addr,asm)
    assert len(raw)<0x600 and set(r[addr:addr+len(raw)])=={255}
    r[addr:addr+len(raw)]=raw
    for p,label in [(0x3b7c,'guard'),(0xb468,'player'),(0xe498,'margin')]:
        jump(r,p,sym[label])

asm="""
.equ cam,0xffff261a
.equ save,0xffff0f20
guard:
 movem.l d0-d5/a0-a1,-(sp)
 lea cam,a0
 move.w 8(a0),d0
 move.w 12(a0),d1
 move.w d0,save
 move.w d1,save+2
 st save+4
 /* Use the player's cell as anchor even if the bob crossed the face. */
 move.w 0xffff441a,d2
 move.w 0xffff441e,d3
 andi.w #0xff00,d2
 andi.w #0xff00,d3
 cmpi.w #0x100,d2
 blo exit
 cmpi.w #0x4f00,d2
 bhs exit
 cmpi.w #0x100,d3
 blo exit
 cmpi.w #0x3100,d3
 bhs exit
 sub.w d2,d0
 sub.w d3,d1
 move.w d0,d4
 addi.w #32,d4
 cmpi.w #319,d4
 bhi exit
 move.w d1,d4
 addi.w #32,d4
 cmpi.w #319,d4
 bhi exit
 moveq #49,d4
 move.w d3,d5
 lsr.w #8,d5
 sub.w d5,d4
 mulu.w #80,d4
 move.w d2,d5
 lsr.w #8,d5
 add.w d5,d4
 lea 0xffff305a,a1
 adda.w d4,a1
 cmpi.b #0x81,(a1)
 beq.s exit
 cmpi.w #80,d0
 bge.s east
 cmpi.b #0x81,-1(a1)
 bne.s south
 addi.w #80,d2
 move.w d2,8(a0)
 bra.s south
east:
 cmpi.w #176,d0
 ble.s south
 cmpi.b #0x81,1(a1)
 bne.s south
 addi.w #176,d2
 move.w d2,8(a0)
south:
 cmpi.w #80,d1
 bge.s north
 cmpi.b #0x81,80(a1)
 bne.s exit
 addi.w #80,d3
 move.w d3,12(a0)
 bra.s exit
north:
 cmpi.w #176,d1
 ble.s exit
 cmpi.b #0x81,-80(a1)
 bne.s exit
 addi.w #176,d3
 move.w d3,12(a0)
exit:
 movem.l (sp)+,d0-d5/a0-a1
 jmp 0x1a5024
player:
 tst.b save+4
 beq.s done
 move.w save,cam+8
 move.w save+2,cam+12
 clr.b save+4
done:
 lea 0xffff4412,a0
 jmp 0xb46e
/* A tilted edge can enter the view even with both flat X outside. */
margin:
 btst #0,0xffff0f01
 beq.s old
 tst.w 0xffff01a8
 beq.s old
 lea 0xffff2458,a1
 cmpi.w #-48,(a1)
 bge.s right
 cmpi.w #-48,4(a1)
 blt.s done_margin
right:
 cmpi.w #239,(a1)
 ble.s draw
 cmpi.w #239,4(a1)
 bgt.s done_margin
draw:
 jmp 0xf335a
done_margin:
 rts
old:
 jmp 0xf3300
"""
