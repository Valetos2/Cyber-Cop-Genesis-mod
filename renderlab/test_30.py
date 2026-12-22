"""test_30.py 38t29.bin 38t30.bin 38t29.gs0 38t29.gs1"""
import sys,struct,tempfile
from pathlib import Path
from test_24 import T,read_ram,clean,scene,at
import numpy as np

def sleep(t,speed):
    t.u.mem_write(0x7104,b'\x4e\x75')
    for start in [0,1,100,486,511,512]:
        for n in (0,1,63,64,65,127,128,129,192,255,256,1024,1984,2048,3968,4096,32767):
            t.write(0x20e4,n*2)
            t.write(0x2a2a,start)
            t.write(0x2a34,0)
            t.write(0x15c,65535)
            t.run(0xf9af4)
            goal=min(512,start+16*min(n//(128//speed),31 if speed==1 else 512))
            assert t.rd(0x15c)==goal,(n,start,t.rd(0x15c),goal)
            t.run(0x70be)
            assert t.rd(0x2a2a)==goal and t.rd(0x2a34)==min(31,n//128)
    print('Sleep preview, wake and PSI',speed,'OK')

def repair(t):
    t.u.mem_write(0x6eda,b'\x4e\x75') # omit HUD
    for items,slot in [((18,82,20),2),((20,82,18),1),((82,82,20),1),((22,82,20),1),((18,82),0)]:
        t.inventory(*items)
        t.write(0x2740,1)
        t.write(0x21ba,82)
        t.write(0x214c,31)
        t.write(0x2a22,15,1)
        t.run(0x7192)
        assert t.rd(0x2f51,1)==18 and t.rd(0x2740)==slot
        assert t.rd(0x21ba)==t.rd(0x2f50+slot,1)
    print('Repair selection: five cases OK')

def lamps(t):
    for c,x,z in [(0,40,34),(1,35,37)]:
        r=clean(t)
        struct.pack_into('>H',r,0x800,c)
        pos=0x305a+at(x,z)
        r[pos]=0x9a
        t.ram=bytes(r)
        for m in [0,2]:
            def shot(d):
                return scene(t,m,x*256+128,z*256+128-d,0,reach)
            for reach in (16,20,24,28,32):
                for d in [12*256,reach*256-1,reach*256+4]:
                    assert bool(shot(d).any())==(d<reach*256),(c,m,reach,d)
            for d in range(3000,8192,13):
                assert shot(d).any(),(c,m,d)
            # Bypass the baked map mask for this synthetic wall.
            struct.pack_into(">H",r,0x1ba0,0x6000|at(x,z-5))
            r[0x305a+at(x,z-3)]=0x81
            t.ram=bytes(r)
            wall=shot(24*256)
            r[pos]=0
            t.ram=bytes(r)
            assert wall.any() and np.array_equal(wall,shot(24*256))
            r[pos]=0x9a
            r[0x305a+at(x,z-3)]=0
            t.ram=bytes(r)
        print('Parking',c,'V0/V1, range limits and wall OK')

with tempfile.TemporaryDirectory() as tmp:
    files=[]
    for i in [3,4]:
        p=Path(tmp)/('%s.ram'%i)
        p.write_bytes(read_ram(Path(sys.argv[i])))
        files.append(p)
    for i in [1,2]:
        sleep(T(sys.argv[i],files[0]),i)
        repair(T(sys.argv[i],files[1]))
    lamps(T(sys.argv[2],files[0]))
    # Matched scenes. Remove Parking poles, the intentional difference.
    from visibility_16 import floors
    import random
    gen=random.Random(3012)
    a,b=[T(file,files[1]) for file in sys.argv[1:3]]
    for c,f,grid in floors(Path(sys.argv[1]).read_bytes()):
        r=clean(a)
        r[0x305a:0x305a+4000]=grid.replace(b'\x9a',b'\0')
        struct.pack_into('>H',r,0x800,c)
        struct.pack_into('>H',r,0x2606,f)
        options=[p for p,v in enumerate(grid) if v==0 and 1<p%80<78 and 1<p//80<48 and any(grid[p+d]==129 for d in (-80,80,-1,1))]
        for i in range(16):
            p=gen.choice(options)
            for k,off in enumerate((0x108,0xf16,0x107)):
                r[off]=255*((i>>k)&1)
            r[0x120]=i%3
            a.ram=b.ram=bytes(r)
            pos=(i%4,256*(p%80)+gen.randrange(32,224),256*(49-p//80)+gen.randrange(32,224),gen.randrange(512)*2,16+4*(i%5))
            def pair(t):
                px=scene(t,*pos)
                buf=t.buf()
                return px.tobytes(),buf[0x40ce:0x418e],buf[0x23b2:0x2454]
            assert pair(a)==pair(b),(c,f,pos)
    print('512 matched synthetic views, two campaigns OK')
