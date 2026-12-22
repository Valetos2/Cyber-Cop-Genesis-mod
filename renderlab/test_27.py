"""38t27. test_27.py 26.bin 27.bin 22.gs8 26.gs1 26.gs2 [section ...].
All game inputs are local and private. See TEST_38T27.md.
"""
import struct,sys,tempfile
from pathlib import Path
from random import Random
from collections import Counter
import numpy as np
from unicorn import UC_HOOK_CODE
from unicorn.m68k_const import UC_M68K_REG_A0
from test_24 import T,scene,read_ram,clean,at,prior
from build_27 import raw26,catalog
from check_scale import draw
from probe import Replay

def strips():
    old,now=[Path(f).read_bytes() for f in sys.argv[1:3]]
    ref=Replay(sys.argv[2],prior.RAM8)
    ref.u.mem_map(0x600000,0x200000)
    actual=Replay(sys.argv[2],prior.RAM8)
    baseline=Replay(sys.argv[1],prior.RAM8)
    ptr=0x600000
    desc=[]
    strides = {old[p+3]:p for p in range(0xec7c,0xf500,128)}
    strides.update({44:0x241dac,21:0x241d2c,11:0x241cac})
    total=0
    for i,((p,before),(q,after)) in enumerate(zip(catalog(old),catalog(now))):
        assert p==q and len(before)==len(after)
        for j,(u,v) in enumerate(zip(before,after)):
            col=raw26(old,u)
            assert col+b'\0'==now[v:v+len(col)+1],(i,j,hex(v))
            # Independent, uncompressed copy with 136 zero bytes or more
            # after each two-pixel strip. No ROM aliasing or suffix reuse.
            ref.u.mem_write(ptr,col)
            ref.u.mem_write(p+4*j,struct.pack('>I',ptr))
            ptr+=256
            total+=1
        size=len(col)
        h={100:98,62:58,43:42,16:15,27:25}.get(size,size-2)
        desc.append((i,len(before)*2,h,strides[size],size))
    print('Guarded strips:',total,flush=True)
    bg=Random(27).randbytes(12288)
    n=0
    delta=Counter()
    for i,w,h,stride,size in desc:
        seen=False
        for x,y,width,height,sh in [(96,64,max(4,w//8),max(4,h//8),h),
                (96,64,w//2,max(4,h//2),h),(97,64,w,h,h),(96,64,w*2,h*2,h),
                (97,65,w*2+1,h*2+1,h),(9,109,w*3,h*3,h),(180,11,w*3+1,h*3,h),
                (96,64,4,4,h),(96,64,11,12,h),(97,64,12,24,h),(96,64,13,35,h),
                (96,64,197,320,h),(3,4,41,127,h),(190,119,20,128,h),
                (96,64,77,121,size),(96,64,97,128,size),(96,64,103,116,size)]:
            spec=(i,w,sh,stride)
            rect=(x,y,width,height)
            b,hit=draw(actual,spec,rect,bg)
            assert (b,hit)==draw(ref,spec,rect,bg),(spec,rect)
            a,hit0=draw(baseline,spec,rect,bg)
            assert b[:4]==b'BEGN' and b[-4:]==b'END!',(spec,rect)
            if a!=b:delta[i]+=1
            seen|=b[4:-4]!=bg
            n+=1
        assert seen,i
    print(n,'draws and hit results vs padded reference OK. Changed vs 26, including synthetic full-height probes:',sum(delta.values()),'on',len(delta),'slots',sorted(delta))

def render():
    t=T()
    base=clean(t)
    cell=0x305a+at(40,36)
    def frame(d,reach=32,yaw=0,m=0):
        t.ram=bytes(base)
        return scene(t,m,int((40.5-(d if yaw else 0))*256),
                     int((36.5-(d if not yaw else 0))*256),yaw,reach)
    for mode in (0,2):
        for yaw in (0,256):
            for k in (0x84,0x85,0x86,0x87,0xa2,0xa4):
                base[cell]=k|(64 if yaw else 0)
                for d in [9,15,16,17,19,21,23,24,28,30,31,32]:
                    ar=frame(d,32,yaw,mode)
                    a=t.rd(0x4fd8,4)&65535
                    assert t.rd(a+2)==15
                    assert t.rd(a+4,4)=={0xa2:0xe2c8,0xa4:0xe2be}.get(k,0xe378)
                    if d>=19:assert t.rd(cell,1)==base[cell]
                    if d<=31:assert np.any(ar[:,96]!=ar[:,0])
    print('Doors in both orientations, both visibility modes, 288 poses OK')
    for tile in (0x8a,0x8f,0x93,0x94,0x95,0x96,0x97,0x99,0x9a,0x9c,0x9d,0x9e,0x9f,0xa0,0xa1,0xa3):
        struct.pack_into('>H',base,0x800,int(tile in (0x9c,0x9d,0x9e)))
        for d in [3,4,5,6,7,8,10,12,14,15]:
            base[cell]=0
            blank=frame(d)
            base[cell]=tile
            bottom=np.where(frame(d)!=blank)[0].max()
            assert bottom==57+180//d,(tile,d,bottom)
    print('160 object floor comparisons OK')
    base[cell]=0
    a=0x4468
    actors={}
    for p in (0x4038,0x4144,0x41ce,0x4250,0x432e,0x4438,0x1f0d4a):
        t.write(0x7c98,0xffff7ca0,4)
        t.write(0x7c9c,0xffff4468,4)
        t.u.mem_write(0xffff4468,bytes(86))
        t.run(p)
        actors[t.rd(a+2)&255]=t.buf()[a:a+86]
    ram=prior.RAM8.read_bytes()
    for b in range(a,0x4f7e,86):
        if ram[b+2]&128:actors.setdefault(ram[b+3],ram[b:b+86])
    assert len(actors)==9
    for typ,obj in actors.items():
        for d in [4,5,8,12,16,17,22,25,30,31,31.85]:
            for wall in ([False,True] if d>=17 else [False]):
                for x in range(34,47):base[0x305a+at(x,33)]=0x81 if wall else 0
                base[a:a+86]=bytes(86)
                blank=frame(d)
                base[a:a+86]=obj
                for off,v in [(8,40*256+128),(12,36*256+128)]:struct.pack_into('>H',base,a+off,v)
                struct.pack_into('>I',base,a+58,0xbd5e)
                yy=np.where(frame(d)!=blank)[0]
                if d>=17:
                    assert bool(len(yy))!=wall and t.rd(0x23b2)==0,(typ,d,wall)
                    if d>=25:assert np.array_equal(frame(d,24),blank) or wall
                if not wall and typ!=16:
                    assert abs(yy.max()-(57+int(180//d)+2*(typ==6)))<=1,(typ,d,yy.max())
    print('Nine enemy types, floor, range, opaque walls and targeting OK')


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:
        saves=[]
        for i,k in enumerate(sys.argv[3:6]):
            f=Path(tmp)/str(i)
            f.write_bytes(read_ram(k))
            saves.append(f)
        prior.RAM8,one,two=saves
        for name in sys.argv[6:] or ['strips','render']:
            globals()[name]()
