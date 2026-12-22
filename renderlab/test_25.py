"""38t25. test_25.py BASE24 NEW25 22.gs8 22.gs2 23.gs0 23.gs1 23.gs2
Use private ROMs and big-endian GST files (or the matching RAM captures).
"""
import sys
import tempfile
from pathlib import Path
from itertools import product
from unicorn import UC_HOOK_CODE
from unicorn.m68k_const import (UC_M68K_REG_D3, UC_M68K_REG_D7,
                               UC_M68K_REG_A5, UC_M68K_REG_A7)
from arena import at
import test_23 as prior
from test_23 import T, prep, read_ram
import test_24 as tests
from build_25 import build


def labels():
    captures=[]
    def label(u,pc,*_):
        addr=u.reg_read(UC_M68K_REG_D3)&65535
        n=1+(u.reg_read(UC_M68K_REG_D7)&65535)
        assert 1<=n<=11 and 0xe91e<=addr<=0xe938-2*(n-1)
        captures.append((addr,bytes(u.mem_read(u.reg_read(UC_M68K_REG_A5),n))))
    old=T(sys.argv[1])
    new=T()
    for t in (old,new):
        t.u.hook_add(UC_HOOK_CODE,label,begin=0xf948a,end=0xf948a)
        t.write(0x270e,0,1)
    def draw(t,item,value):
        t.inventory(item)
        if item&63 in gauges:t.write(gauges[item&63],value)
        t.write(0x138,255,1)
        t.run(0xf937c)
        assert t.u.reg_read(UC_M68K_REG_A7)==0xfffffe04 and len(captures)==1
        return captures.pop()
    gauges={**dict.fromkeys(range(5),0x2a2e),18:0x272e,20:0x272c}
    count=0
    for extra,i in product((0,64),range(35)):
        start,label0=draw(old,i|extra,1)
        values=range(128 if i<5 else 4) if i in gauges else (0,)
        for n in values:
            suffix=b' '+str(n).encode() if i in gauges else b''
            assert draw(new,i|extra,n)==(start,label0+suffix)
            count+=1
    for n in (100,65500,65436):
        new.write(0x2798,n)
        draw(new,0,127)
        deadline=((n+100)&65535) or 1
        assert new.rd(0x13a)==deadline
        for elapsed,value in [(1,99),(2,3),(3,0),(99,127)]:
            new.write(0x2798,n+elapsed)
            new.write(0x2a2e,value)
            new.run(0xf937c)
            assert captures.pop()==(0xe928,('gun 1 '+str(value)).encode())
            assert new.rd(0x13a)==deadline
            new.run(0xf937c)
            assert not captures
        new.write(0x2798,deadline)
        new.run(0xf937c)
        assert not new.rd(0x13a) and not captures
    print(count,'title strings and original positions, redraw and timer rollover OK')


def panels():
    for campaign,mouse,screen in product(range(2),range(2),(25,26,27)):
        for scanman in (14,28|64):
            t=prep(screen,scanman)
            t.write(0x200,mouse)
            t.write(0x800,campaign)
            t.run(0x72ac)
            assert t.rd(0x26b8,4)==0x2106 and t.rd(0x21ba)==screen
            assert not t.rd(0xf3d,1)
        t=prep(25,26,27,6,92,28)
        t.write(0x200,mouse)
        t.write(0x800,campaign)
        t.write(0x2740,screen-25)
        t.write(0x21ba,screen)
        items=t.buf()[0x2f50:0x2f84]
        steps=[]
        def action(u,p,*_):steps.append(t.rd(0x21ba))
        t.u.hook_add(UC_HOOK_CODE,action,begin=0x72ac,end=0x72ac)
        t.run(0x72ac)
        assert steps==[screen,28,screen]
        assert t.rd(0x26b8,4)==0x87c8 and not t.rd(0xf3d,1)
        assert t.rd(0x2178,4)==(0x2483dc if campaign else 0x792f4)
        assert t.rd(0x217e)==10*(screen-25)
        assert t.rd(0x2740)==screen-25 and t.rd(0x21ba)==screen
        assert t.buf()[0x2f50:0x2f84]==items
        if not mouse:assert t.rd(0x202c)==0x5a0a and t.rd(0x270a,1)
        ref=prep(28,screen)
        ref.write(0x200,mouse)
        ref.write(0x800,campaign)
        ref.run(0x72ac)
        assert ref.rd(0x21ba)==screen
        ref.run(0x72ac)
        for off,n in ((0x202a,4),(0x2178,4),(0x217c,2),(0x217e,2),(0x2180,2),(0x270a,1)):
            assert t.rd(off,n)==ref.rd(off,n)
    for it in (89,90,91):
        t=prep(it,28)
        t.run(0x72ac)
        assert t.rd(0x26b8,4)==0x2106 and not t.rd(0xf3d,1)
    print('Scanman: both campaigns, pad/mouse, Screen 1/2/3, broken or absent unit OK')


def parkour():
    from visibility_16 import floors
    maps={(c,f):grid for c,f,grid in floors(Path(sys.argv[2]).read_bytes())}
    assert len(maps)==32
    assert not any({25,20,19}<={x&63 for x in grid} for grid in maps.values())
    t=T()
    base=bytes(tests.clean(t))
    def init(n):
        t.u.mem_write(0xffff0000,base)
        t.write(0x2a38,n)
        t.write(0x2712,255,1)
        t.run(0x29f6)
        t.run(0x3f02)
        t.write(0x221a,0)
        t.write(0x243e,0)
        t.write(0x443c,0)
        t.write(0x4444,0)
        return t.rd(0x4440)
    def stage(move=0,j=0,n=22):
        ys=[]
        for i in range(n):
            if i==j:
                t.run(0x9dea)
                t.run(0x9dbe)
            if i==j+1:t.run(0x9dc6)
            t.write(6,t.rd(4))
            t.write(4,254 if i<move else 255)
            for pc in (0x3b46,0xac1e,0x3b7c,0xb428):t.run(pc)
            assert t.rd(0x2624)<=511
            ys.append((t.rd(0x441c)-h,t.rd(0x2624)))
        return ys
    for n in range(6):
        h=init(n)
        assert h==[150,130,130,130,130,110][n]
        a=stage()
        assert a[-1]==(0,h*2) and max(a)==(150,h*2+150),(n,a)
        print('Profile',n,'standing / peak camera',a[-1][1],max(a)[1])
        for c,f,x,z,yaw,extra in [(1,7,1.5,44,0,False),(0,5,10,24.5,768,False),
                                  (0,4,15,32.5,768,False),(0,4,16,32.5,768,True),
                                  (0,11,21.5,25.5,768,True),(0,11,21.8,25.5,768,True)]:
            init(n)
            grid=bytearray(maps[c,f])
            if extra:
                p=at(12,32) if f==4 else at(20,25)
                assert grid[p]==0
                grid[p]=0x99
            t.u.mem_write(0xffff305a,bytes(grid))
            for p,v in [(0x800,c),(0x2606,f),(0x441a,x*256),(0x2622,x*256),
                        (0x441e,z*256),(0x2626,z*256),(0x260c,yaw),(0x443a,yaw)]:
                t.write(p,int(v))
            a=stage(6,0) if f==11 else stage(13,8)
            b=stage(6,0)
            end=[a[-1][0],b[-1][0]]
            if extra:end.append(stage(6,0)[-1][0])
            expect=[113,129] if c else ([113] if extra else [])+[129,233 if h<150 else 129]
            # Late arrival under a low ceiling. The 260-unit body has
            # already started descending when it reaches the seat edge.
            if x==21.8 and h==130:expect[-1]=129
            assert end==expect,(n,c,f,extra,end,expect)
            if end[-1]==233:
                peak=stage()
                assert max(peak)[0]==512-2*h and peak[-1][0]==233
    print('All 32 maps, six jump routes x six profiles, ceiling and repeated jumps OK')


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as td:
        paths=[]
        for i,path in enumerate(sys.argv[3:]):
            f=Path(td)/str(i)
            f.write_bytes(read_ram(path))
            paths.append(f)
        prior.RAM8,prior.RAM2=paths[:2]
        target=Path(td)/'out.bin'
        build(sys.argv[1],target)
        assert target.read_bytes()==Path(sys.argv[2]).read_bytes()
        labels()
        panels()
        parkour()
        tests.saves()
        tests.supplies()
        tests.psy()
        tests.jump()
        prior.breach()
        prior.world()
        tests.render()
        tests.stripes(paths[2:])
