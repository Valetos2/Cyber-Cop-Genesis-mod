"""38t26. test_26.py BASE25 NEW26 24.gs0 24.gs1
Optional regression arguments after those four: BASE24 22.gs8 22.gs2 23.gs0 23.gs1 23.gs2
All GST inputs can be replaced by their 65536-byte big-endian RAM segments.
"""
from pathlib import Path
from itertools import product
import sys
import struct
import tempfile
import numpy as np
from unicorn import UC_HOOK_CODE, UC_HOOK_MEM_READ, UC_HOOK_MEM_WRITE
from unicorn.m68k_const import UC_M68K_REG_A3,UC_M68K_REG_PC
from arena import at
from build_19 import catalog,decode
from build_26 import build
from visibility_16 import floors
from test_23 import T,read_ram,scene
import test_23 as prior
import test_24 as tests
import test_25 as prev


def nearby(save):
    def make(file,count):
        t=T(file,save)
        for p in (0x3742,0x6738,0x6e98,0x6be2,0x6f06,0x2190,0x51bc,0x5122,0xdf6e):
            t.u.mem_write(p,bytes.fromhex('4e75'))
        t.write(0x2442,0xffff3800,4)
        t.write(0x21b6,0)
        t.write(0x21b8,0)
        for j,d in enumerate([-81,-1,79,-80,0,80,-79,1,81]):
            t.write(0x3800+d,0x3a if j<count else 0,1)
        touched=[]
        def trace(u,kind,p,*_):
            if 0xffff2f84<=p<=0xffff2f9f or u.reg_read(UC_M68K_REG_PC) in (0x6f3c,0x6f44,0x6ada,0x6aee,0x7288):
                touched.append(p)
        t.u.hook_add(UC_HOOK_MEM_READ|UC_HOOK_MEM_WRITE,trace)
        t.touched=touched
        t.run(0x9df2)
        assert t.buf()[0x2f84:0x2f8d]==bytes([9])*count+bytes([255])*(9-count)
        return t
    def weapons(t):return [k&63 for k in t.buf()[0x2f50:0x2f84] if (k&63)<5]
    old=make(sys.argv[1],9)
    for _ in range(15):old.run(0x6f2e)
    assert old.rd(0x2742)==16 and old.rd(0x2f94,1)==1 and weapons(old)==[0]
    old.run(0x6ace)
    assert old.rd(0x2f94,1)==255 and weapons(old)==[0,1]
    print('25: Gun 2 from index 16, $2F94 changed from 01 to FF')
    for n in range(10):
        t=make(sys.argv[2],n)
        touched=t.touched
        touched.clear()
        for _ in range(30):
            last=t.rd(0x2742)
            t.run(0x6f2e)
            assert t.rd(0x2742)==(last+1)%max(n,1)
            assert t.rd(0x21bc)==(9 if n else 65535)
        assert touched and all(0xffff2f84<=p<=0xffff2f8c for p in touched),(n,set(map(hex,touched)))
        before=t.buf()[0x2f50:0x2fa0]
        for j in (9,10,16,24,128,32767,32768,65534,65535):
            t.write(0x2742,j)
            touched.clear()
            t.run(0x6ace)
            t.run(0x727c)
            assert not touched and t.buf()[0x2f50:0x2fa0]==before
            t.run(0x6f2e)
            assert t.rd(0x2742)==0
        if n:
            t.write(0x2742,n-1)
            def grenades():return sum(k&63==9 for k in t.buf()[0x2f50:0x2f84])
            held=grenades()
            t.run(0x6ace)
            assert grenades()==held+1 and weapons(t)==[0]
            assert t.buf()[0x2f8d:0x2fa0]==before[61:]
    print('26: 0..9 real items, wrap, invalid selections, pickup including slot 9 OK')


def projector(gs0,gs1,update):
    old,new=[Path(p).read_bytes() for p in sys.argv[1:3]]
    for i in [57,58,59]:
        for oldp,newp in zip(catalog(old)[i][1],catalog(new)[i][1]):
            assert new[newp:newp+101]==decode(old,oldp)[0]+bytes(1)
    for reach,m in product(range(16,33,4),[0,2]):
        first,last=[T(file,gs0) for file in sys.argv[1:3]]
        def show(t):return scene(t,m,reach=reach)
        a,b=show(first),show(last)
        assert bool(np.any(a!=b))==(reach>20),(m,reach)
        if reach==32:
            assert last.rd(0x6cce+2)==27 and last.rd(0x6cce)==5123
            assert np.count_nonzero(a!=b)==163
    print('GS0, V0 and V1: depth 5123, visible R24..32, absent R16 and R20')
    ptrs={catalog(old)[i][0] for i in (57,58,59)}
    def render(file,byte,phase):
        t=T(file,gs1)
        ram=bytearray(t.ram)
        struct.pack_into('>H',ram,0x29ac,phase)
        t.ram=bytes(ram)
        def end(u,p,*args):
            if t.rd(0x40ba,4) in ptrs and byte is not None:
                u.mem_write(u.reg_read(UC_M68K_REG_A3),bytes([byte]))
        t.u.hook_add(UC_HOOK_CODE,end,begin=0xc3946,end=0xc3946)
        return scene(t,reach=32)
    for phase in range(4):
        a,b,c=[render(sys.argv[1],val,phase) for val in (None,0,0x77)]
        d,e=[render(sys.argv[2],val,phase) for val in (0,0x77)]
        assert np.array_equal(b,d) and np.array_equal(d,e)
        assert np.count_nonzero(a!=d)==15 and set(np.where(a!=d)[0])=={92}
        assert np.count_nonzero(c!=d)==41
    print('GS1, 4 phases: 15 stray pixels on row 92 removed, 96 columns retained')
    t=T(ram=gs0)
    base=tests.clean(t)
    obj=0x305a+at(56,40)
    def frame(d,reach,yaw,m,tile=0x91):
        base[obj]=tile
        t.ram=bytes(base)
        return scene(t,m,int((56.5-(d if yaw else 0))*256),
                     int((38.5-(d if not yaw else 0))*256),yaw,reach)
    n=0
    for m,yaw,r in product((0,2),(0,256),range(16,33,4)):
        for distance in (13,14,15,16,17,r-1,r,r+0.25,r+1):
            a=frame(distance,r,yaw,m,0)
            b=frame(distance,r,yaw,m)
            assert bool(np.any(a[:,88:104]!=b[:,88:104]))==(distance<=r),(m,yaw,r,distance)
            assert t.rd(obj,1)==0x91 and t.rd(0x6bc8,4)<=0xffff6c78
            if distance>16:assert t.rd(0x23b2)==0
            n+=1
        if r>=20:
            a=frame(18,r,yaw,m,0)
            b=frame(18,r,yaw,m,0xd1)
            assert np.array_equal(a,b)
            wall=[at(x,34) for x in range(50,63)] if not yaw else [at(51,z) for z in range(32,46)]
            for k in wall:base[0x305a+k]=0x81
            # This wall does not exist on 5F. Its synthetic position is not
            # a valid lookup into the immutable 5F wall mask. Mark edited
            # geometry in view and rely on the live V1 depth test.
            struct.pack_into(">H",base,0x1ba0,at(56,30) if not yaw else at(48,38))
            assert np.array_equal(frame(18,r,yaw,m,0),frame(18,r,yaw,m))
            for k in wall:base[0x305a+k]=0
    print(n,'range tests across displaced base, no duplicates, broken and hidden OK')
    for a,b in [(0xffff7c42,0xffff4fd8),(0xffff6bcc,0xffff51e4)]:
        t.u.mem_write(0xffff0000,bytes(base))
        t.write(obj,0x91,1)
        t.write(0x2622,0x2680)
        t.write(0x2626,0x2680)
        t.write(0x260c,256)
        t.write(0xf0c,0x2000)
        t.write(0x6bc8,a,4)
        t.write(0x4fd4,b,4)
        t.u.mem_write(0xb42e,bytes.fromhex('4e75'))
        t.run(update.symbols['extra26'])
        assert (t.rd(0x6bc8,4),t.rd(0x4fd4,4))==(a,b)
    print('Both queue guards OK')


def natural(save):
    t=T(ram=save)
    initial=tests.clean(t)
    count=0
    cases=set()
    for c,f,grid in floors(Path(sys.argv[2]).read_bytes()):
        if 0x91 not in grid:continue
        base=bytearray(initial)
        struct.pack_into('>H',base,0x800,c)
        struct.pack_into('>H',base,0x2606,f)
        base[0x305a:0x305a+4000]=grid
        for k,b in enumerate(grid):
            if b!=0x91:continue
            X,Z=k%80,47-k//80
            for yaw,dx,dz in ((0,0,1),(256,1,0),(512,0,-1),(768,-1,0)):
                for dist in [18,23,27,31]:
                    x,z=X-dist*dx,Z-dist*dz
                    if x<1 or z<1 or x>78 or z>48 or grid[at(x,z)]:continue
                    if not any(grid[at(x+i*dx,z+i*dz)]==0x81 for i in range(1,dist-2)):continue
                    for m in (0,2):
                        def snap(tile):
                            base[0x305a+k]=tile
                            t.ram=bytes(base)
                            return scene(t,m,x*256+128,z*256+128,yaw,32)
                        a=snap(0x91)
                        b1=snap(0)
                        assert np.array_equal(a,b1),(c,f,X,Z,x,z,m)
                        base[0x305a+k]=0x91
                        count+=1
                        cases.add((c,f,k))
    assert len(cases)==25 and count==246
    print(count,'occlusion tests in production maps,',len(cases),'projectors')


def crabs(save):
    t=T(ram=save)
    where=[]
    nr=0
    for c,f,grid,slots in floors(Path(sys.argv[2]).read_bytes(),True):
        assert not any(b&63 in (62,63) for b in grid)
        nr+=grid.count(0x91)
        for j in range(0,len(slots),86):
            crab=slots[j:j+86]
            if crab[2:4]!=b'\x81\x1b':continue
            X,Z=struct.unpack_from('>HxxH',crab,8)
            where.append((c,f,X,Z))
            t.u.mem_write(0xffff0000,t.ram)
            base=tests.clean(t)
            struct.pack_into('>H',base,0x800,c)
            struct.pack_into('>H',base,0x2606,f)
            base[0x305a:0x305a+4000]=grid
            pos=0x4468+j
            def shot(d,r,m,live):
                base[pos:pos+86]=crab if live else bytes(86)
                t.ram=bytes(base)
                return scene(t,m,X-d*256 if f==2 else X,
                             Z if f==2 else Z-d*256,256 if f==2 else 0,r)
            for m,r in product((0,2),range(16,33,4)):
                if f==2:
                    for tile in [0x91,0xd1]:
                        base[0x305a+at(52,17)]=tile
                        for d in range(14,30):
                            a=shot(d,r,m,False)
                            target=t.rd(0x23b2)
                            b=shot(d,r,m,True)
                            assert bool(np.any(a!=b))==(d<=r),(f,m,r,tile,d)
                            assert t.rd(pos)==d*256-1 and t.rd(pos+32)==58
                            if d>=17:assert t.rd(0x23b2)==target,(r,m,tile,d,target,t.rd(0x23b2))
                else:
                    for d in (3,10,16,18):
                        a=shot(d,r,m,False)
                        b=shot(d,r,m,True)
                        assert bool(np.any(a!=b))==(d==3)
            print('Live $811B',c,f,X,Z,'slot',hex(pos),'OK')
    assert where==[(0,2,16256,3968),(0,8,16512,11648)] and nr==25
    print('3F distance 14..29, live projector and broken, L1 behind doors, 32 maps OK')


if __name__=='__main__':
    assert len(sys.argv) in (5,11)
    with tempfile.TemporaryDirectory() as td:
        def ram(name,p):
            target=Path(td)/name
            target.write_bytes(read_ram(p))
            return target
        temp=Path(td)/'test.bin'
        update=build(sys.argv[1],temp)
        assert temp.read_bytes()==Path(sys.argv[2]).read_bytes()
        gs0,gs1=ram('gs0',sys.argv[3]),ram('gs1',sys.argv[4])
        nearby(gs0)
        projector(gs0,gs1,update)
        crabs(gs0)
        natural(gs0)
        if len(sys.argv)>5:
            sys.argv[1]=sys.argv[5]
            paths=[ram(str(i),p) for i,p in enumerate(sys.argv[6:])]
            prior.RAM8,prior.RAM2=paths[:2]
            prev.labels()
            prev.panels()
            prev.parkour()
            tests.saves()
            tests.supplies()
            tests.psy()
            tests.jump()
            prior.breach()
            prior.world()
            tests.render()
            tests.stripes(paths[2:])
