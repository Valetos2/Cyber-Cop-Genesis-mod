"""An enclosed level within the normal test-map namespace."""
import struct

XS, ZS = range(6,43), range(8,37)
DOORS = ((14,18), (14,22))
def at(x,z):
    return (49-z)*80+x

def layout():
    tiles = bytearray(4000)
    def line(x1,z1,x2,z2):
        for x in range(x1,x2+1):
            for z in range(z1,z2+1):
                tiles[at(x,z)] = 0x81
    for z in (8,18,22,27):
        line(6,z,22,z)
    for x in (6,22):
        line(x,9,x,26)
    for x in (10,18):
        line(x,12,x,18)
    for x in (8,20):
        line(x,13,x,16)
    for x in (11,17):
        line(x,15,x,16)
    for x in (9,12,16,19):
        line(x,19,x,20)
        line(x,24,x,26)
    line(13,25,15,25)
    for x,z in DOORS:
        tiles[at(x,z)] = 0x84
    # Fixed props for overdraw tests. The lane through both doors is clear.
    for z in (19,20,21,23,24):
        for x in (13,15):
            tiles[at(x,z)] = 0x93
    for x,z in [(7,13),(9,14),(19,13),(21,14),(12,23),(16,23)]:
        tiles[at(x,z)] = 0xd3
    for x,z in [(7,11),(21,11),(14,24)]:
        tiles[at(x,z)] = 0x95
    # East gallery. At x32.5,z12.5 the two steps are 18 and 22 cells
    # away, with paired short columns for a visible near-field reference.
    for z in (8,36):
        line(22,z,42,z)
    for x in (22,42):
        line(x,9,x,35)
    line(22,30,29,30)
    line(35,30,42,30)
    for x in (29,35):
        line(x,30,x,34)
    line(29,34,35,34)
    for x in (27,37):
        line(x,25,x,26)
    for z in (10,11,12):
        tiles[at(22,z)] = 0
    return tiles


def install(r, V, W, F, assemble, jump):
    from pitch import code
    src = layout()
    begin = struct.unpack_from('>I',r,F['lab_map36b']+24)[0]
    assert begin == 0x18045a
    r[begin:begin+4000] = src
    version = r.index(b'38t13')
    r[version:version+5] = b'lab07'
    for k, label in [(0,'start render test'), (1,'classic renderer'), (4,'culling only')]:
        p = F[f'menu36_title_{k}']
        r[p:p+24] = label.ljust(24).encode()
    # Aim down the gallery at boot; the old spawn is reachable on foot.
    for k in (0x18534a,0x18536a):
        assert struct.unpack_from('>H',r,k)[0] == 0x0e80
        struct.pack_into('>H',r,k,0x2080)
    # No random ambient spawns in the benchmark. Leave AI untouched.
    assert r[0x2158:0x215c] == bytes.fromhex("4eba1238")
    r[0x2158:0x215c] = bytes.fromhex("4e714e71")
    # Hide Continue without scanning the real saves. Bypass password entry.
    jump(r, F['main36_text']+18, F['main36_no_save_1'])
    raw, sym = assemble(0x1a1000, control + code())
    assert len(raw) < 0x2000
    r[0x1a1000:0x1a1000+len(raw)] = raw
    for target, label in [(F['start_original36'],'both'),(F['start_mission36'],'base'),
                          (0x1f08d4,'fast'),(0xf01e8,'keys'),(0xf92d6,'chord'),
                          (F['lab_start36b'],'both'),(0xe4d0,'tilt'),
                          (0xf7954,'band')]:
        jump(r,target,sym[label])
    jump(r,0x2140,sym['finish_view'],True)
    # Private copy made at build time. Keep the general polygon calls
    # (shapes, effects etc) untouched. Relocate all external PC-relative
    # calls through local JMPs. $E276 is internal, $47BA/$E2AE absolute.
    poly = 0x1a3000
    size = 0xe2ae-0xe184
    r[poly:poly+size] = r[0xe184:0xe2ae]
    jump(r,poly+size,0xe146)
    jump(r,poly+size+6,0xe074)
    for p,offset in [(0xe19c,0),(0xe240,6),(0xe272,6)]:
        k = poly+p-0xe184+2
        struct.pack_into('>h',r,k,poly+size+offset-k)
    # The sloped edge advances *before* the first scanline. At the
    # right clip boundary floor(191 - epsilon) would expose hidden
    # geometry through a one-pixel crack. Seed the 16.16 fraction at
    # $ffff only there. Both windings occur; leave flat walls alone.
    for reg,src,off in [(2,'a1',0x74),(0,'a3',0xa8)]:
        site = poly+off
        dest = poly+0x200+reg*16
        stub,_ = assemble(dest,f"""
            moveq #-1,d{reg}
            move.w ({src}),d{reg}
            cmpi.w #191,d{reg}
            beq.s 1f
            ext.l d{reg}
        1:  rts
        """)
        assert len(stub) <= 16
        struct.pack_into('>HH',r,site,0x6100,dest-site-2)
        r[dest:dest+len(stub)] = stub
    # Keep stepped tilt on a joypad even if no mouse is present.
    jump(r,0x184944,0x184958)
    return sym


control = """
.set mode,0xffff0f00
.set reach,0xffff0f0c
.set ticks,0xffff0f02
.set frames,0xffff0f04
.set slope,0xffff01a8
.set camera,0xffff261a
.set quad,0xffff2458
.set tmp,0xffff0f40
both:
 moveq #3,d0
 tst.b 0xffff0f10
 beq.s enter
 moveq #2,d0
 bra.s enter
base: moveq #0,d0; bra.s enter
fast: moveq #2,d0
enter:
 move.w d0,mode
 move.w 0xffff0f12,reach
 bne.s 1f
 move.w #0x1400,reach
1:
 clr.l ticks
 clr.l 0xffff0f08
 clr.w 0xffff0800
 move.w #0x100,0xffff026c
 jmp 0xa56
/* Real three-button pads: A+B for pitch, A+C for the portal test.
 * Convert the buffered B/C edge only, no repeats on held keys. */
chord:
 cmpi.l #0x2106,0xffff26b8
 bne.s 1f
 tst.b 0xffff270a
 bne.s 1f
 move.w 0xffff0004,d2
 not.w d2
 and.w 0xffff0006,d2
 btst #6,0xffff0005
 beq.s combo
 /* C in the 3D view steps the range; do not emit its gameplay action. */
 btst #5,d2
 beq.s 6f
 ori.b #4,0xffff0f0a
6:
 ori.w #0x20,0xffff0004
 bra.s 1f
combo:
 andi.w #0x30,d2
 or.b d2,0xffff0f0a
 ori.w #0x30,0xffff0004
1:
 move.w 0xffff014a,d2
 jmp 0xf92dc
keys:
 move.b 0xffff0f0a,d1
 clr.b 0xffff0f0a
 btst #2,d1
 beq.s 7f
 tst.b 0xffff0f08
 bne.s 7f
 addi.w #0x400,reach
 cmpi.w #0x1800,reach
 bls.s store_range
 move.w #0x1000,reach
store_range:
 move.w reach,0xffff0f12
7:
 btst #4,d1
 beq.s 8f
 ori.w #4,d0
8:
 btst #5,d1
 beq.s 9f
 ori.w #1,d0
9:
 btst #2,d0
 beq.s 1f
 btst #6,0xffff0005
 bne.s tilt_key
 btst #4,d1
 bne.s tilt_key
 bsr swap_view
 bra.s 1f
tilt_key:
 move.w slope,d1
 addi.w #40,d1
 cmpi.w #80,d1
 ble.s 2f
 moveq #-80,d1
2:
 move.w d1,slope
 move.w d1,0xffff01aa
 addi.w #70,d1
 move.w d1,0xffff01c0
 move.w #-1,0xffff23b0
1:
 btst #1,d0
 beq.s 3f
 eori.w #1,mode
3:
 btst #0,d0
 beq.s 4f
 tst.b 0xffff0f08
 bne.s 4f
 btst #6,0xffff0005
 beq.s doors
 eori.w #2,mode
4:
 jmp 0xf021e
/* A+Z: step across three door settings from the starting side.
 * No intervention if the player is anywhere near the doors. */
doors:
 cmpi.w #0x1000,0xffff441e
 bhs.s 4b
 move.l a0,-(sp)
 lea 0xffff3a18,a0
 cmpi.b #0x84,(a0)
 bne.s 1f
 clr.b (a0)
 bra.s 5f
1:
 cmpi.b #0x84,-320(a0)
 bne.s 2f
 clr.b -320(a0)
 bra.s 5f
2:
 move.b #0x84,(a0)
 move.b #0x84,-320(a0)
5:
 movea.l (sp)+,a0
 bra.s 4b
/* A+X at rest: jump between the two observation points. */
swap_view:
 tst.b 0xffff270a
 bne.s 1f
 move.w #0x2080,d1
 cmpi.w #0x1700,0xffff441a
 blo.s 2f
 move.w #0x0e80,d1
2:
 move.w d1,0xffff441a
 move.w d1,0xffff2622
 move.w #0xc80,0xffff441e
 move.w #0xc80,0xffff2626
 clr.w 0xffff443a
 clr.w 0xffff260c
1:
 rts
finish_view:
 jsr 0xcf72
 movem.l d0-d7/a0-a6,-(sp)
 addq.w #1,frames
 move.w 0xffff2798,d4
 move.w d4,d3
 sub.w ticks,d4
 move.w d3,ticks
 move.w mode,d2
 lea 0xffff8934,a1
 moveq #16,d0
 bsr digit
 move.w d2,d0
 andi.w #1,d0
 addi.w #27,d0
 bsr digit
 moveq #22,d0
 bsr digit
 move.w d2,d0
 lsr.w #1,d0
 andi.w #1,d0
 addi.w #27,d0
 bsr digit
 lea 0xffff9534,a1
 moveq #18,d0
 bsr digit
 moveq #0,d0
 move.b reach,d0
 divu.w #10,d0
 move.l d0,d1
 addi.w #27,d0
 bsr digit
 swap d1
 move.w d1,d0
 addi.w #27,d0
 bsr digit
 lea 0xffff9d34,a1
 moveq #4,d0
 bsr digit
 moveq #27,d0
 cmpi.b #0x84,0xffff3a18
 beq.s 6f
 addq.w #1,d0
6:
 bsr digit
 moveq #27,d0
 cmpi.b #0x84,0xffff38d8
 beq.s 7f
 addq.w #1,d0
7:
 bsr digit
 lea 0xffffb334,a1
 moveq #20,d0
 bsr digit
 andi.l #0xffff,d4
 divu.w #10,d4
 moveq #0,d0
 move.w d4,d0
 divu.w #10,d0
 swap d0
 addi.w #27,d0
 bsr digit
 swap d4
 move.w d4,d0
 addi.w #27,d0
 bsr digit
 movem.l (sp)+,d0-d7/a0-a6
 rts
digit:
 lsl.w #5,d0
 lea 0x30716,a0
 adda.w d0,a0
 .rept 8
 move.l (a0)+,(a1)+
 .endr
 lea 480(a1),a1
 rts
"""
