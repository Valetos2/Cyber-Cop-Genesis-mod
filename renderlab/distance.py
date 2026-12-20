"""LAB02. Add only masonry beyond the normal octant lists."""
import struct
from arena import XS, ZS, at
from visibility import lists, cut, grid


# For each octant and each of the two new depths, one byte per signed
# row-major displacement. Bits are eight sub-sectors of the octant. A
# bit allows the wall if *any* yaw in that sub-sector can see it.
BIAS = 28*80+28
STRIDE = 2*BIAS+4  # slots addressed as (octant*4)*(STRIDE/4)


def make_mask(rom):
    tris = [struct.unpack_from('>h',rom,0x11508+i)[0] for i in range(0,1280,2)]
    out = bytearray(16*STRIDE)
    for dz in range(-28,29):
        for dx in range(-28,29):
            if not 14**2 <= dx*dx+dz*dz <= 28**2:
                continue
            offset = BIAS+dx-80*dz
            for i in range(512):
                s,c = tris[i],tris[i+128]
                z = dx*s+dz*c
                x = dx*c-dz*s
                # One cell on either axis covers the combined extent of
                # the source and target squares. Allow projection rounding.
                if abs(x)*256 > 98*z+385*(abs(c)+abs(s)):
                    continue
                nearest = z-(abs(s)+abs(c)+1)//2
                sector = ((i+32)&511) >> 6
                bit = 1 << ((i>>3)&7)
                for k,depth in enumerate((20,24)):
                    if nearest < depth*32768:
                        out[offset+(8*k+sector)*STRIDE] |= bit
    return out


def streams(rom,base):
    # Records: 12-bit live map index, two door bits and one 'behind
    # masonry' flag. Same geometric test as V1; V0 ignores the flags.
    data = bytearray(16000)
    walls = [(x,z) for x in XS for z in ZS if grid[at(x,z)] == 0x81]
    groups = list(map(set,lists(rom)))
    vectors = [(0,1),(1,1),(1,0),(1,-1),(0,-1),(-1,-1),(-1,0),(-1,1)]
    cache = {}
    for z in ZS:
        for x in XS:
            if grid[at(x,z)] == 0x81:
                continue
            root = len(data)
            struct.pack_into('>I',data,4*at(x,z),base+root)
            data.extend(bytes(32))
            candidates = [[] for _ in vectors]
            for u,v in walls:
                dx,dz = u-x,v-z
                r2 = dx*dx+dz*dz
                # A wall can intersect the viewport at a larger radial
                # distance than the depth test, especially at the edges.
                if r2 < 14**2 or r2 > 28**2:
                    continue
                mask = cut(x,z,u,v)
                key = at(u,v) | (0x4000 if mask < 0 else mask)
                for i,(a,b) in enumerate(vectors):
                    forward = dx*a+dz*b
                    if forward+3 < abs(dx*b-dz*a) or (dx,dz) in groups[i]:
                        continue
                    candidates[i].append((r2,key))
            for j,extra in enumerate(candidates):
                items = tuple(k for _,k in sorted(extra))
                if items not in cache:
                    cache[items] = base+len(data)
                    data.extend(struct.pack(f'>{len(items)+1}H',*items,65535))
                struct.pack_into('>I',data,root+4*j,cache[items])
    return data


def install(rom,base,assemble,jump):
    data = streams(rom,base)
    lut = base+len(data)
    data.extend(make_mask(rom))
    end = base+len(data)
    print('Wall extension:',len(data),'end',hex(end))
    assert end < 0x3f0000
    assert all(rom[i:i+2]==bytes((0x51,(i>>16)-0x20)) for i in range(base,end,2))
    rom[base:end] = data
    raw,sym = assemble(0x1a5000,f'.set table,{base:#x}\n.set lut,{lut+BIAS:#x}\n.set stride,{STRIDE}\n'+code)
    assert len(raw) < 0x1000
    rom[0x1a5000:0x1a5000+len(raw)] = raw
    assert rom[0x3b7c:0x3b82]==bytes.fromhex('4ef9000f2d88')
    assert rom[0xcf8e:0xcf94]==bytes.fromhex('0c6810000000')
    jump(rom,0x3b7c,sym['visit_all'])
    jump(rom,0xcf8e,sym['gate'])


code = """
.set reach,0xffff0f0c
/* Keep D0 (kind) intact. Only kind 1 can pass the old depth cap. */
gate:
 cmpi.w #0x1000,(a0)
 blt.s draw
 cmpi.w #1,d0
 bne.s skip
 move.w (a0),d0
 cmp.w reach,d0
 bge.s skip
 moveq #1,d0
draw:
 jmp 0xcf96
skip:
 jmp 0xcf7e

/* $F2D88 invokes the original or the V1 pass first. No additional
 * pickups, timers or actor constructors. Reserve headroom for actors. */
visit_all:
 jsr 0xf2d88
 cmpi.w #0x1000,reach
 bls exit
 tst.b 0xffff0f08
 bne exit
 movem.l d0-d7/a0-a6,-(sp)
 move.w 0xffff2622,d0
 lsr.w #8,d0
 cmpi.w #80,d0
 bhs done
 move.w 0xffff2626,d1
 lsr.w #8,d1
 cmpi.w #50,d1
 bhs done
 add.w d1,d1
 lea 0xffff404a,a1
 add.w (a1,d1.w),d0
 lea lut,a4
 suba.w d0,a4
 lsl.w #2,d0
 lea table,a1
 move.l (a1,d0.w),d5
 beq done
 movea.l d5,a1
 move.w 0xffff260c,d0
 move.w d0,d5
 lsr.w #4,d5
 addi.w #64,d0
 lsr.w #5,d0
 andi.w #28,d0
 movea.l (a1,d0.w),a1
 cmpi.w #0x1800,reach
 bne.s 2f
 addi.w #32,d0
2:
 mulu.w #stride/4,d0
 adda.l d0,a4
 lea 0xffff263a,a0
 lea 0xffff305a,a2
 moveq #0,d4
 btst #1,0xffff0f01
 beq.s again
 move.w #0x4000,d4
 cmpi.b #0x84,0xffff3a18
 bne.s 1f
 ori.w #0x1000,d4
1:
 cmpi.b #0x84,0xffff38d8
 bne.s again
 ori.w #0x2000,d4
again:
 move.w (a1)+,d0
 bmi.s done
 move.w d0,d1
 and.w d4,d1
 bne.s again
 andi.w #0xfff,d0
 btst d5,(a4,d0.w)
 beq.s again
 lea (a2,d0.w),a3
 cmpi.b #0x81,(a3)
 bne.s again
 cmpi.l #0xffff6bc8,0xffff5724
 bhs.s done
 cmpi.l #0xffff51e8,0xffff4fd4
 bhs.s done
 add.w d0,d0
 lea 0x2b3e80,a5
 move.w (a5,d0.w),d1
 move.w d1,d0
 andi.w #0xff00,d0
 move.w d0,8(a0)
 lsl.w #8,d1
 move.w d1,12(a0)
 movem.l d4-d5/a0-a2/a4,-(sp)
 jsr 0xcf02
 movem.l (sp)+,d4-d5/a0-a2/a4
 bra.s again
done:
 movem.l (sp)+,d0-d7/a0-a6
exit:
 rts
"""
