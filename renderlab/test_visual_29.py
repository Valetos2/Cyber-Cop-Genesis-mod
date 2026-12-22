"""38t28.bin 22.gs8. Inject individual edits in Unicorn, no image output."""
import hashlib
from pathlib import Path
import struct
import sys
import tempfile

import numpy as np
from unicorn import UC_HOOK_CODE
from unicorn.m68k_const import (UC_M68K_REG_A0, UC_M68K_REG_A1, UC_M68K_REG_D0,
                               UC_M68K_REG_D2, UC_M68K_REG_D4, UC_M68K_REG_D7)
from test_24 import T, read_ram, at, clean, scene
from visibility_16 import floors
from visual_29 import edits, REGULAR

P, A, RAM = 0x4412, 0x4468, 0xffff0000

def first(slots, kind, x=None):
    return next(slots[p:p+86] for p in range(0,len(slots),86)
                if int.from_bytes(slots[p+2:p+4],'big') == kind
                and (x is None or slots[p+8] == x))

def profiles(t):
    base = bytes(clean(t))
    for n, half in enumerate([150,130,130,130,130,110]):
        t.u.mem_write(RAM, base)
        t.write(0x2a38,n)
        t.write(0x2712,255,1)
        t.run(0x29f6)
        t.run(0x3f02)
        assert t.rd(P+2) == 0x8002
        assert [t.rd(P+i) for i in [44,46,48]] == [256,half,64]
    return t.buf()  # Carter

def movement(t, levels):
    base = profiles(t)
    def start(actor):
        t.u.mem_write(RAM,base)
        t.u.mem_write(RAM+A,actor)
        for p in (0x800,0x221a,0x243e,0x443c,0x4444):
            t.write(p,0)
    def probe(x,z,entry=0xb2ec):
        for reg,val in [(UC_M68K_REG_A0,RAM+P),(UC_M68K_REG_D0,x),
                        (UC_M68K_REG_D2,z),(UC_M68K_REG_D7,0)]:
            t.u.reg_write(reg,val)
        t.run(entry)
        return t.u.reg_read(UC_M68K_REG_D7) & 0xffff
    for kind, floor, half, height in [(0x801c,2,128,196),(0x8004,0,64,192)]:
        start(first(levels[floor][1],kind))
        assert [t.rd(A+i) for i in (44,46,48)] == [half,height,96]
        x,z = t.rd(A+8),t.rd(A+12)
        limit = 256+half
        for sign in (-1,1):
            for d in (limit-1,limit,limit+1):
                for dx,dz in ((d,0),(0,d),(d,d)):
                    assert bool(probe(x+sign*dx,z+sign*dz)) == (d<=limit)
        assert probe(x+128,z+128)==24 and probe(x+128,z+129)==12
        if kind == 0x801c:
            t.u.reg_write(UC_M68K_REG_A1,RAM+A)
            t.u.reg_write(UC_M68K_REG_D4,100)
            t.run(t.rd(A+74,4))
            assert t.rd(A+58,4)==0xc4e0 and t.rd(A+2)==kind
            assert probe(x+limit,z) and not probe(x+limit+1,z)
        print(hex(kind),'last contact',limit,'first separation',limit+1)
    # Straight along X on Original L6. Keep the actual walls, spawn and
    # hitbox. Suppress the robot AI so it cannot change the measured gap.
    grid, slots = levels[13]
    robot = first(slots,0x801c,26)
    assert struct.unpack_from('>H',robot,12)[0] == 2*256+128
    assert all(grid[at(x,z)] == 0x81 for x in range(23,29) for z in (0,4))
    start(robot)
    t.u.mem_write(RAM+0x305a,grid)
    # The low wall ends at 256 exclusive. The high wall starts at 1024.
    for z,hit in [(319,True),(320,False),(959,False),(960,True)]:
        assert bool(probe(t.rd(A+8),z,0xb2aa)) == hit
    def lane(offset, distance, slow=False):
        start(robot)
        t.u.mem_write(RAM+0x305a,grid)
        t.write(0x2606,13)
        t.write(A+58,0xb426,4)
        rx,rz = t.rd(A+8),t.rd(A+12)
        for p in (P+8,0x2622): t.write(p,rx-distance)
        for p in (P+12,0x2626): t.write(p,rz-offset)
        for p in (P+40,0x260c): t.write(p,256)
        xs = []
        for tick in range(68 if slow else 18):
            if slow:
                t.write(P+42,0x1000)
                t.u.reg_write(UC_M68K_REG_A0,RAM+P)
                t.run(0xb0d4)
            else:
                t.write(6,t.rd(4))
                t.write(4,254)
                for pc in (0x3b46,0xac1e,0x3b7c,0xb428): t.run(pc)
            assert t.rd(P+12)==rz-offset and (t.rd(A+8),t.rd(A+12))==(rx,rz)
            xs.append(t.rd(P+8)-rx)
        return xs
    assert lane(320,512,True)[-1]==-392
    past = lane(320,512)
    assert past[6:8]==[-396,-313] and past[-1]>384
    assert lane(320,536)[-1]==-420
    assert lane(300,512)[-1]==-396
    print('L6 lane, slow, accelerated, different phase and different offset OK')

def graphics(old,new,levels):
    base = clean(old)
    gray = first(levels[2][1],0x801c)
    other = [first(levels[i][1],k) for i,k in
             [(0,0x8004),(0,0x8006),(1,0x811a),(2,0x811b),(3,0x8119)]]
    phase = None
    def pose(u,*args):
        if phase is not None and u.reg_read(UC_M68K_REG_A0) == RAM+A:
            u.mem_write(RAM+A+32,phase.to_bytes(2,'big'))
    for t in (old,new):
        t.u.hook_add(UC_HOOK_CODE,pose,begin=0x3bf97c,end=0x3bf97c)
    def draw(t,actor,d,h=220,up=0):
        r = bytearray(base)
        struct.pack_into('>H',r,0x800,0)
        struct.pack_into('>H',r,0x2624,h)
        struct.pack_into('>H',r,0x441c,110)
        if actor:
            r[A:A+86] = actor
            y = int.from_bytes(actor[10:12],'big')+up
            struct.pack_into('>HHH',r,A+8,40*256+128,y,36*256+128)
            struct.pack_into('>I',r,A+58,0xbd5e)
        t.ram = bytes(r)
        image = scene(t,0,41*256,36*256+128-d*256,0,32)
        if actor:
            assert t.rd(A+10)==y and t.buf()[A+44:A+50]==actor[44:50]
            if phase is not None: assert t.rd(A+32)==phase
        return image
    for d,dy in [(4,2),(5,2),(6,1),(8,1),(9,0)]:
        for phase in range(62,76):
            a,b = draw(old,gray,d),draw(new,gray,d)
            assert a.any() and np.array_equal(b,np.roll(a,dy,axis=0))
        phase = None
        for obj in other:
            assert np.array_equal(draw(old,obj,d),draw(new,obj,d))
        assert np.array_equal(draw(old,gray,d,up=24),draw(new,gray,d,up=24))
    assert np.array_equal(draw(old,gray,5,180),np.roll(draw(new,gray,5,180),-1,axis=0))
    print('70 poses, 25 controls, airborne and lower camera OK')

def main():
    src = Path(sys.argv[1]).read_bytes()
    changes = edits(src)
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)/'capture'
        path.write_bytes(read_ram(sys.argv[2]))
        old,new = (T(sys.argv[1],path) for _ in range(2))
    for p,data in changes.items(): new.u.mem_write(p,data)
    def tile(t): return bytes(t.u.mem_read(REGULAR,64))
    assert hashlib.sha256(tile(new)).hexdigest() == 'b03c428d0312a124d6e3192fbcd0265f21329db6846df8caa0dde0d72f6181a8'
    assert sum(a!=b for a,b in zip(tile(old).hex(),tile(new).hex()))==5
    levels = {f:(grid,slots) for c,f,grid,slots in floors(src,True) if c==0}
    assert int.from_bytes(src[0x8d3c:0x8d3e],'big') == 22
    assert src[0x8c1a+22:0x8c1a+24] == bytes((12,6))
    for t in (old,new): movement(t,levels)
    graphics(old,new,levels)

if __name__=='__main__':
    main()

