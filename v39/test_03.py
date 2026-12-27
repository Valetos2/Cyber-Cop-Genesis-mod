"""39t03 checks. Usage: test_03.py 39t02.bin 39t03.bin v37.bin snapshot.ram"""
import sys
import struct
import hashlib
from pathlib import Path
from random import Random

import numpy as np
from unicorn import UC_HOOK_CODE
from unicorn.m68k_const import UC_M68K_REG_D0

from build_03 import Patch, ROBOT, catalog, table
from check_scale import draw
from test_robot_blue import setup, sprites, world, other_palettes
from test_24 import T, clean, scene, at


def columns(old,new,patch):
    # Check every byte after the re-pack, including transparent guard reads.
    left=catalog(old)
    right=catalog(new)
    changed=0
    count=0
    for i,((p,a),(q,b)) in enumerate(zip(left,right)):
        assert p==q and len(a)==len(b)
        for k,(u,v) in enumerate(zip(a,b)):
            source=patch.raw[i][k]
            n=len(source)+1
            x,y=old[u:u+n],new[v:v+n]
            assert x[-1]==y[-1]==0
            if i not in ROBOT:
                assert x==y,(i,k)
            else:
                assert x[98:]==y[98:]
                for l in range(98):
                    for shift in (0,4):
                        s=(source[l]>>shift)&15
                        g=(x[l]>>shift)&15
                        d=(y[l]>>shift)&15
                        assert bool(g)==bool(d)
                        expected=s
                        if s==4:
                            expected=3 if shift else 5
                        elif s==6:
                            expected=5 if shift else 7
                        elif i in (278,279) and s==9 and g==10:
                            expected=10
                        assert d==expected,(i,k,l,d,expected)
                        changed+=int(d!=g)
                count+=1
    assert count==960 and changed
    print('All columns and guards, D coverage and indices, changed texels',changed,flush=True)


def chairs(old,new,ram,patch):
    # Every valid cache key including both horizontal alignments. Keep a
    # non-uniform background so clearing transparent nibbles is observable.
    raw=Path(old).read_bytes()
    keys=[(i,w) for i,w in enumerate(raw[0x1af000:0x1af780]) if w]
    assert len(keys)==1088
    for slot,values in ((7,(2,4)),(9,(4,6))):
        a,b=setup(old,new,ram,slot)
        lut=table(*values)
        bg=Random(3903).randbytes(12288).translate(lut)
        hits=[]
        def record(u,pc,*_):
            hits.append(pc)
        for r,pc in ((a,0x1ad0ac),(b,patch.symbols['chairBlue'])):
            r.u.hook_add(UC_HOOK_CODE,record,begin=pc,end=pc)
        for key,w in keys:
            i=175+(key>>2&7)
            h=key>>5
            parity=key>>1&1
            x=96+((w//2+parity)&1)
            rect=(x,64,w,h)
            desc=(i,32,58,0xf1fc)
            hits.clear()
            xbuf,hit=draw(a,desc,rect,bg)
            ybuf,other=draw(b,desc,rect,bg)
            assert hits==[0x1ad0ac,patch.symbols['chairBlue']],(key,rect,hits)
            assert hit==other and xbuf[:4]==ybuf[:4]==b'BEGN'
            assert xbuf[-4:]==ybuf[-4:]==b'END!'
            assert xbuf[4:-4].translate(lut)==ybuf[4:-4],(key,i,rect)
        print(slot,len(keys),'chair cache hits with exact remap, masks and guards',flush=True)


def vision(old,new,ram):
    # With a special palette the same metal pattern uses the active ramp.
    # No changes to the room, including a chair and a special door.
    a,b=T(old,ram),T(new,ram)
    tests=0
    for mode in range(1,5):
        for t in (a,b):
            clean(t)
            t.write(0x800,1)
            t.write(0x2606,9)
            t.run(0x50f4)
            t.u.reg_write(UC_M68K_REG_D0,mode)
            t.run(0x5122)
            t.write(0x305a+at(39,30),0x93,1)
            t.write(0x305a+at(40,34),0xa2,1)
            t.write(0x305a+at(41,32),0x9c,1)
            t.ram=t.buf()
        assert a.ram[0x284c:0x289c]==b.ram[0x284c:0x289c]
        for yaw in range(0,1024,32):
            x,y=(scene(t,2,40*256+128,24*256+128,yaw,32) for t in (a,b))
            assert np.array_equal(x,y),(mode,yaw)
            tests+=1
    print(tests,'special-vision room renders identical',flush=True)


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Enable assertions for the test suite')
    old,new,v37,ram=map(Path,sys.argv[1:5])
    patch=Patch(old.read_bytes(),v37.read_bytes())
    data=patch.install()
    assert data==new.read_bytes()
    assert data[0x1f98ce:0x1f98d3]==b'39t03'
    assert int.from_bytes(data[398:400],'big')==sum(k for k, in struct.iter_unpack('>H',data[512:])) & 65535
    columns(old.read_bytes(),data,patch)
    chairs(old,new,ram,patch)
    other_palettes(old,new,ram)
    vision(old,new,ram)
    for slot in (7,8,9):
        world(old,new,ram,slot)
        sprites(old,new,v37,ram,slot)
    print('PASS',hashlib.sha256(data).hexdigest())
