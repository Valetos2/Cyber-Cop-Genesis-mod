"""39t02 regressions. Use the private 39t01, 39t02 and 39t01 Parking GS1."""
from pathlib import Path
import hashlib
import struct
import sys
import tempfile
from itertools import product

import numpy as np
from unicorn import UC_HOOK_CODE
from unicorn.m68k_const import UC_M68K_REG_A0, UC_M68K_REG_A7, UC_M68K_REG_D0

from build_02 import Patch
from test_24 import T, clean, scene, at, read_ram


def update(buf, *values):
    for k, v in values:
        struct.pack_into('>H', buf, k, v & 65535)


def retreat(old, new):
    assert old.rd(0x1ba0) == 0x636c and old.rd(0x2606) == 6
    hole = old.ram[0x305a:0x305a+4000]
    positions = [0x305a+at(54,z) for z in (44,48)]
    for p in positions:
        assert old.ram[p] == 0x95
    for t in (old,new):
        saved = t.ram
        for i in range(41):
            x,z = 0x4396+i*64, 0x2cef-i*6
            a,b = [scene(t,m,x,z,782,32) for m in (0,2)]
            assert np.array_equal(a,b) and t.rd(0xe84,1)==0
            assert t.buf()[0x305a:0x305a+4000] == hole
            # All the barrels in row 44 can project to the same pixels.
            # Check each queue entry and remove that row as a group.
            objs=[(t.rd(a+8,1),t.rd(a+12,1)) for a in range(
                0x6bcc,t.rd(0x6bc8,4)&65535,86) if t.rd(a+2)==7]
            for p in positions:
                buf=bytearray(saved)
                for q in range(p-4,p+1):
                    if buf[q]==0x95:
                        buf[q]=0
                t.ram=bytes(buf)
                blank = scene(t,2,x,z,782,32)
                if i>=10:
                    assert objs.count((54,49-(p-0x305a)//80)) == int(t is new)
                    assert bool(np.any(b != blank)) == (t is new), (i,p)
                t.ram = saved
    print('41 PAN poses, V0/V1, live mask off, both reference barrels after the old cutoff')
    for x,m,expected in [(0x4396,2,0),(0x4180,2,1),(0x4180,0,0)]:
        scene(new,m,x,0x2cef,782,32)
        assert bool(new.rd(0xe84,1)) == expected
        new.write(0xf18,255,1)
        new.run(0x2d8376)
        for column,glyph in [(2,22),(3,27+(m>>1)),(9,13),(10,27+expected)]:
            p = 0x8934+column*512
            assert new.buf()[p:p+32] == new.u.mem_read(0x30716+32*glyph,32)
    print('Debug V1 M0 / V1 M1 / V0 M0 glyphs OK')


def barrels(old,new):
    base = clean(old)
    cell = 0x305a+at(40,40)
    def frame(t,tile):
        base[cell] = tile
        t.ram = bytes(base)
        return scene(t,mode,x,z,yaw,reach)
    n = 0
    for tile,mode,yaw,reach in product((0x95,0xd5,0x9c),range(4),(0,256),range(16,33,4)):
        update(base,(0x800,int(tile==0x9c)),(0x2606,3),(0x1ba0,65535))
        for d in sorted({12,15,15.75,16,16.25,reach-1,reach,reach+.25,reach+1}):
            x = int((40.5-(d if yaw else 0))*256)
            z = int((40.5-(d if not yaw else 0))*256)
            blank = frame(new,0)
            a = frame(new,tile)
            if reach==16 or d<15.5:
                assert np.array_equal(a,frame(old,tile))
            else:
                assert bool(np.any(blank!=a)) == (d<=reach),(tile,mode,yaw,reach,d)
            assert new.rd(cell,1)==tile
            assert new.rd(0x6bc8,4)<=0xffff6c22
            if d>16:
                assert not new.rd(0x23b2)
            n += 1
        if reach>=20:
            x,z = (5760,10368) if yaw else (10368,5760)
            # A synthetic wall cannot use an intact map's precomputed mask.
            update(base,(0x1ba0,0x3000|at(34,40) if yaw else 0x3000|at(40,34)))
            wall = [at(34,i) if yaw else at(i,34) for i in range(34,47)]
            for j in wall:
                base[0x305a+j]=0x81
            assert np.array_equal(frame(new,tile),frame(new,0))
            for j in wall:
                base[0x305a+j]=0
    print(n,'range checks, 96 occlusions, no duplicate barrels or distant aim targets')


def heights(t):
    # Exercise the actual yard32 branch. Use the old roof and the saved
    # square as independent predicates. Include invalid records and rim.
    a=0x4412
    t.u.reg_write(UC_M68K_REG_A0,0xffff0000+a)
    # JSR yard32 / SNE D0 / RTS. Consume Z on the 68000 itself,
    # before the host can read a lazily evaluated status register.
    t.u.mem_write(0x1ef000, bytes.fromhex('4eb9003dd9e456c04e75'))
    t.write(0x26c,0)
    t.write(0x2606,6)
    count=0
    for camp in (0,1):
        t.write(0x800,camp)
        mask=t.u.mem_read(0x3dbd1a+500*camp,500)
        for cx,cz in [(76,39),(1,1),(78,1),(1,48),(78,48),(41,25)]:
            t.write(0x1ba0,0x6000|at(cx,cz))
            for x in range(max(0,cx-10),min(80,cx+11)):
                for z in range(max(0,cz-10),min(50,cz+11)):
                    i=at(x,z)
                    air=mask[i//8] & (1<<(i%8))
                    hole=0<x<79 and 0<z<49 and -8<=x-cx<=7 and -7<=z-cz<=8
                    t.write(a+8,x*256+128)
                    t.write(a+12,z*256+128)
                    t.run(0x1ef000)
                    assert bool(t.u.reg_read(UC_M68K_REG_D0)&255) == bool(air or hole),(camp,cx,cz,x,z)
                    count+=1
    t.write(0x800,0)
    t.write(a+8,71*256+128)
    t.write(a+12,40*256+128)
    for floor,breach,lab in [(6,65535,0),(6,0x536c,0),(6,0x6fa0,0),(6,0x636c,258),(2,0x636c,0)]:
        t.write(0x2606,floor)
        t.write(0x1ba0,breach)
        t.write(0x26c,lab)
        t.run(0x1ef000)
        assert not (t.u.reg_read(UC_M68K_REG_D0)&255)
    print(count,'height checks, both maps and all corners, plus inactive records')


def roof(old,t,patch):
    # Real star candidates, after viewport checks and nibble occlusion.
    # Predict each pass at the plane in Python, independently of the 68k
    # integer division. No open doors in this group of views.
    sky,lit=[],[]
    def star(u,*_):
        p=u.reg_read(UC_M68K_REG_A0)
        vx,vz=struct.unpack('>hh',u.mem_read(p+3228,4))
        h=u.mem_read(p-2,1)[0]
        dy=512-t.rd(0xf38)
        x=(t.rd(0xf20)*h+vx*dy)//(256*h)
        z=(t.rd(0xf22)*h+vz*dy)//(256*h)
        inside=68<=x<=78 and 32<=z<=47
        yard=False
        if 68<=cx<=78 and 32<=cz<=47:
            if not (0<=x<80 and 0<=z<50):
                yard=True
            else:
                i=at(x,z)
                yard=bool(mask[i//8] & (1<<(i%8)))
        sky.append((p,inside or yard))
    def light(u,*_):
        lit.append(u.reg_read(UC_M68K_REG_A0))
    hs=[]
    for addr,fn in [(patch.symbols['skyPoint'],star),(0x3dd936,light)]:
        hs.append(t.u.hook_add(UC_HOOK_CODE,fn,begin=addr,end=addr))
    count=allowed=0
    for camp in (0,1):
        mask=t.u.mem_read(0x3dbd1a+500*camp,500)
        for cx,cz in [(71,40),(68,36),(66,36),(59,42),(72,34)]:
            i=at(cx,cz)
            if mask[i//8] & (1<<(i%8)):
                continue
            for yaw,m,pitch in product(range(0,1024,64),(0,1),(0,-36,-64)):
                buf=bytearray(old.ram)
                for door in [(34,45),(68,27)]:
                    buf[0x305a+at(*door)]=0x84
                update(buf,(0x800,camp),(0x1a8,pitch),(0x1c0,pitch+70),(0x2624,260))
                t.ram=bytes(buf)
                sky.clear()
                lit.clear()
                scene(t,m,cx*256+128,cz*256+128,yaw,32)
                assert t.rd(0xf96)==0
                assert [p for p,show in sky if show]==lit,(camp,cx,cz,yaw,m,pitch,sky,lit)
                assert t.u.reg_read(UC_M68K_REG_A7)==0xfffffe04
                count+=len(sky)
                allowed+=len(lit)
    for h in hs:
        t.u.hook_del(h)
    assert 0<allowed<count
    print(count,'ray decisions match, visible',allowed,'occluded',count-allowed)
    for breach in (0xffff,0x536c,0x6fa0):
        for yaw,mode in product(range(0,1024,64),range(4)):
            data=bytearray(old.ram)
            update(data,(0x1ba0,breach),(0x1a8,-64),(0x1c0,6))
            saved=old.ram
            old.ram=t.ram=bytes(data)
            a,b=[scene(q,mode,71*256+128,40*256+128,yaw,16) for q in (old,t)]
            assert np.array_equal(a,b)
            old.ram=saved
    print('192 inactive blast views unchanged')


def run(src,dst,save):
    p=Patch(src.read_bytes())
    p.install()
    assert p.r==dst.read_bytes()
    ram=read_ram(save)
    with tempfile.TemporaryDirectory() as td:
        path=Path(td)/'frame.ram'
        path.write_bytes(ram)
        old,new=[T(f,path) for f in (src,dst)]
        retreat(old,new)
        heights(new)
        roof(old,new,p)
        old.ram=new.ram=ram
        barrels(old,new)
    print('PASS',hashlib.sha256(p.r).hexdigest())


if __name__=='__main__':
    if not __debug__:
        raise SystemExit("Enable assertions for the test suite")
    run(*map(Path,sys.argv[1:4]))
