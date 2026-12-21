"""Private data: python test_17.py test16.bin test17.bin a_5F.ram [samples]"""
from random import Random
from pathlib import Path
import struct,sys
import numpy as np
from visibility_16 import floors
from test_14 import draw
from probe import Replay
from build_17 import rows,START
from unicorn.m68k_const import UC_M68K_REG_PC,UC_M68K_REG_A7

def run(prev,now,ref,count):
    rng=Random(1701)
    original=Path(prev).read_bytes()
    u,v=Replay(prev,ref),Replay(now,ref)
    ok=0
    base=bytearray(u.ram)
    base[0x1ba0:0x1ba2]=b'\xff\xff'
    base[0x26c:0x26e]=bytes(2)
    raw=Path(now).read_bytes()
    ptr=int.from_bytes(raw[0x1aa2f6:0x1aa2fa],'big')
    # Test the cartridge lookup and decoder (not just the Python RLE).
    def prep(x,z):
        v.write(0x2622,x*256+128)
        v.write(0x2626,z*256+128)
        v.u.reg_write(UC_M68K_REG_A7,0xfffffd00)
        v.u.emu_start(ptr,0x1a5024,count=3000)
        assert v.u.reg_read(UC_M68K_REG_PC)==0x1a5024
        return v.rd(0xe84,1)
    v.u.mem_write(0xffff0000,bytes(base))
    v.write(0xf0c,24*256)
    v.write(0xf00,2)
    v.write(0xe7d,0xabcdef,3)
    v.write(0xe85,0xfedcba,3)
    checks=0
    for (c,f,grid),(i,j,mask) in zip(floors(original),rows(original),strict=True):
        assert (i,j)==(c,f)
        v.write(0x800,c)
        v.write(0x2606,f)
        v.u.mem_write(0xffff305a,grid)
        for k,r in enumerate(mask):
            y,x=divmod(k,20)
            cells=[a+b*80 for a in range(x*4,x*4+4) for b in range(y*4,min(y*4+4,50)) if grid[a+b*80]!=129]
            if not cells:continue
            n=rng.choice(cells)
            assert prep(n%80,49-n//80)
            assert v.u.mem_read(0xffff0e00,125)==r.tobytes()
            assert v.rd(0xe7d,3)==0xabcdef and v.rd(0xe85,3)==0xfedcba
            checks+=1
        assert not prep(0,0) and not prep(80,10) and not prep(10,50)
        v.write(0x1ba0,(f<<12)+55)
        assert not prep(n%80,49-n//80)
        v.write(0x1ba0,(((f+1)%16)<<12)+55)
        assert prep(n%80,49-n//80)
        v.write(0x1ba0,65535)
        for lab in (256,257,258):
            v.write(0x26c,lab)
            assert not prep(n%80,49-n//80)
        v.write(0x26c,0)
    print(checks,'nonempty camera groups + 32 floors, bounds, lab & blast bypass OK',flush=True)
    for c,f,grid in floors(original):
        # $81 only for synthetic wall comparisons. Use the same live resolver
        # and renderer as the reference; no other floor's actor indices.
        data=bytearray(base)
        struct.pack_into('>H',data,0x800,c)
        struct.pack_into('>H',data,0x2606,f)
        data[0x305a:0x305a+4000]=bytes(k if k==129 else 0 for k in grid)
        u.ram=v.ram=bytes(data)
        clear=[a for a,t in enumerate(grid) if t!=129 and 0<a//80<49 and 0<a%80<79]
        for j in range(count):
            n=rng.choice(clear)
            x,z=(n%80)*256+rng.randrange(1,256),(49-n//80)*256+rng.randrange(1,256)
            yaw=rng.randrange(512)*2
            pitch=rng.choice((-75,-32,0,20,68))
            r=(16,20,24,28,32,24,28,32)[j%8]
            params=(2+(j//4+j)%2,x,z,yaw,pitch,r)
            a=draw(u,*params)
            b=draw(v,*params)
            assert bool(v.rd(0xe84,1))==(r>=24),(c,f,n,params)
            assert a==b,(c,f,j,params,sum(x!=y for x,y in zip(a,b)),u.rd(0x5724,4),v.rd(0x5724,4))
            assert v.rd(0x5724,4)<=0xffff6bc8 and v.rd(0x4fd4,4)<=0xffff51e8
            ok+=1
        if f%4==3:print('paired world buffers',ok,c,f,flush=True)

if __name__=='__main__':run(*sys.argv[1:4],int(sys.argv[4]) if len(sys.argv)>4 else 32)
