"""Compile conservative visibility streams. Local ROM input only."""
from functools import lru_cache
import struct
from arena import XS, ZS, DOORS, at, layout

TABLE = 0x2b0000
grid = layout()
door_bit = {at(*xz): 0x1000 << i for i,xz in enumerate(DOORS)}


@lru_cache(None)
def cut(x,z,u,v):
    """-1 behind masonry, 0 unconditional, otherwise door bits blocking it.

    Cover the entire pencil of rays from any point in a unit cell to
    any point in the target cell. Keep a margin of one cell after a
    barrier. Never suppress door updates (map types 5..7 mutate).
    """
    if (u,v) in DOORS:
        return 0
    side = abs(u-x) > abs(v-z)
    a,b,c,d = (x,z,u,v) if side else (z,x,v,u)
    n = abs(c-a)
    block = 0
    for k in range(1,n-1):
        m = a + (k if c > a else -k)
        # Intersect the convex hull of two squares with m+0.5.
        l,h = sorted(((2*k-1)*(d-b),(2*k+1)*(d-b)))
        lo = b + l//(2*n)
        hi = b - (-h//(2*n))
        doors = 0
        for t in range(lo,hi+1):
            idx = at(m,t) if side else at(t,m)
            if grid[idx] == 0x81:
                continue
            if idx not in door_bit or side:
                break
            doors |= door_bit[idx]
        else:
            if not doors:
                return -1
            if doors in door_bit.values():
                block |= doors
    return block


def lists(rom):
    for p in struct.unpack_from('>8I',rom,0x11a0a):
        offsets = []
        while rom[p:p+2] != b'\x80\x00':
            dx,dz = struct.unpack_from('>hh',rom,p)
            assert dx % 256 == dz % 256 == 0
            offsets.append((dx//256,dz//256))
            p += 4
        yield offsets


def compile_streams(rom):
    # 4000 absolute pointers, 4000 (X,Z) pairs, then eight pointers per
    # viewer cell. Stream length is not bounded by the dynamic actor pool.
    data = bytearray(24000)
    orders = list(lists(rom))
    # LAB02: eight offset tables shared between all observers. Each
    # index fits in a byte; reserve E5/E6/E7 for door guards and FF to end.
    assert max(map(len,orders)) <= 228
    data.extend(bytes(32))
    for j,offsets in enumerate(orders):
        struct.pack_into('>I',data,24000+j*4,TABLE+len(data))
        for dx,dz in offsets:
            data.extend(struct.pack('>h',dx-80*dz))
    cache = {}
    for z in ZS:
        for x in XS:
            i = at(x,z)
            struct.pack_into('BB',data,16000+2*i,x,z)
            if grid[i] == 0x81:
                continue
            if len(data) & 1:
                data.append(255)
            root = len(data)
            struct.pack_into('>I',data,i*4,TABLE+root)
            data.extend(bytes(32))
            for j,offsets in enumerate(orders):
                entries = []
                for index,(dx,dz) in enumerate(offsets):
                    u,v = x+dx,z+dz
                    if not (u in XS and v in ZS):
                        continue
                    mask = cut(x,z,u,v)
                    if mask > 0:
                        entries.append(0xe4+(mask>>12))
                    if mask >= 0:
                        entries.append(index)
                key = bytes(entries)
                if key not in cache:
                    cache[key] = TABLE+len(data)
                    data.extend(key)
                    data.append(255)
                struct.pack_into('>I',data,root+4*j,cache[key])
    if len(data) & 1:
        data.append(255)
    return data


def install(rom,assemble,jump):
    data = compile_streams(rom)
    end = TABLE+len(data)
    assert end < 0x3f0000
    assert all(rom[i:i+2] == bytes((0x51,(i >> 16)-0x20)) for i in range(TABLE,end,2))
    rom[TABLE:end] = data
    print('Cell stream bytes:',len(data))
    raw,sym = assemble(0x1a4000,code)
    assert len(raw) < 0x1000
    rom[0x1a4000:0x1a4000+len(raw)] = raw
    jump(rom,0x3b82,sym['visit'])
    jump(rom,0x9784,sym['invalidate'])
    return end


code = """
.set mode,0xffff0f00
.set dirty,0xffff0f08
invalidate:
 st dirty
 move.w #0x1000,0xffff0f0c
 andi.w #1,mode
 jmp 0x1f44ae

visit:
 lea 0xffff263a,a0
 btst #1,mode+1
 beq native
 tst.b dirty
 bne native
 move.w 8(a3),d4
 andi.w #0xff00,d4
 move.w d4,0xffff2612
 lsr.w #8,d4
 cmpi.w #80,d4
 bhs native
 move.w 12(a3),d5
 andi.w #0xff00,d5
 move.w d5,0xffff2614
 lsr.w #7,d5
 cmpi.w #100,d5
 bhs native
 lea 0xffff404a,a1
 add.w (a1,d5.w),d4
 lea 0xffff305a,a2
 adda.w d4,a2
 lsl.w #2,d4
 lea 0x2b0000,a1
 move.l (a1,d4.w),d5
 beq native
 movea.l d5,a1
 move.w 0xffff260c,d0
 addi.w #64,d0
 lsr.w #5,d0
 andi.w #28,d0
 movea.l (a1,d0.w),a1
 lea 0x2b5dc0,a5
 move.l (a5,d0.w),d5
 moveq #0,d4
 cmpi.b #0x84,0xffff3a18
 bne.s 1f
 ori.w #1,d4
1:
 cmpi.b #0x84,0xffff38d8
 bne.s fetch
 ori.w #2,d4
fetch:
 moveq #0,d0
 move.b (a1)+,d0
 cmpi.b #0xe4,d0
 blo.s ordinary
 cmpi.b #0xff,d0
 beq end
 and.w d4,d0
 beq.s guarded
 addq.l #1,a1
 bra.s fetch
guarded:
 move.b (a1)+,d0
ordinary:
 movea.l d5,a5
 add.w d0,d0
 move.w (a5,d0.w),d0
 lea (a2,d0.w),a3
 moveq #0,d2
 move.b (a3),d2
 move.w d2,d3
 andi.w #63,d2
 beq.s fetch
 move.w a3,d0
 subi.w #0x305a,d0
 add.w d0,d0
 lea 0x2b3e80,a5
 move.w (a5,d0.w),d1
 move.w d1,d0
 andi.w #0xff00,d0
 move.w d0,8(a0)
 lsl.w #8,d1
 move.w d1,12(a0)
 cmpi.w #7,d2
 bhi.s dispatch
 cmpi.w #4,d2
 bls.s dispatch
 subq.b #1,(a3)
dispatch:
 move.w d3,d0
 lsl.w #2,d2
 lea 0x6588,a5
 movea.l (a5,d2.w),a5
 movem.l d4-d5/a1-a2,-(sp)
 jsr (a5)
 movem.l (sp)+,d4-d5/a1-a2
 bra fetch
end:
 rts
native:
 jmp 0x3b88
"""
