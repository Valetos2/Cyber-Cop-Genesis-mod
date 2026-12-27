"""Private 39t02 palette lab. test_robot_blue.py 39t02.bin experiment.bin v37.bin snapshot.ram"""
import struct
import sys
import hashlib
from random import Random
from pathlib import Path
import numpy as np
from test_24 import T,clean,scene,at
from probe import Replay
from check_scale import draw
from check_seams import pixels
from robot_blue import ROBOT,ORIGINAL,UNDITHERED,columns,SIGNATURE
from unicorn import UC_HOOK_MEM_READ
from unicorn.m68k_const import UC_M68K_REG_D0
from itertools import product


def palette(r,slot):
    a=struct.unpack_from('>I',r,0x22850c+slot*4)[0]
    return r[a:a+46]


def setup(old,new,ram,slot):
    a,b=Replay(old,ram),Replay(new,ram)
    for t,file in zip((a,b),(old,new)):
        p=palette(Path(file).read_bytes(),slot)
        mem=bytearray(t.ram)
        mem[0x284c:0x286c]=p[:32]
        mem[0x800:0x802]=b'\0\1'
        mem[0x2606:0x2608]=slot.to_bytes(2,'big')
        t.ram=bytes(mem)
    return a,b


def sprites(old,new,v37,ram,slot):
    raw=Path(v37).read_bytes()
    assert hashlib.sha256(raw).hexdigest()==UNDITHERED
    a,b=setup(old,new,ram,slot)
    bg=Random(527).randbytes(12288)
    bg=pixels(bg)
    # No palette aliases in the test background.
    bg=np.take([0,1,2,4,4,6,6,7,8,9,10,11,12,13,14,15],bg).astype('u1')
    bg=(bg[:,::2]*16+bg[:,1::2]).reshape(128,24,4).transpose(1,0,2).tobytes()
    strides={raw[p+3]:p for p in range(0xec7c,0xf500,128)}
    strides.update({44:0x241dac,21:0x241d2c,11:0x241cac})
    palA,palB=(np.array(struct.unpack('>16H',r.ram[0x284c:0x286c])) for r in (a,b))
    n=diff=0
    for i,cols in enumerate(columns(raw)):
        w,size=len(cols)*2,len(cols[0])
        h={100:98,62:58,43:42,16:15,27:25}.get(size,size-2)
        desc=(i,w,h,strides[size])
        for rect in [(96,64,w,h),(97,64,w+1,h+1),(97,65,13,35),(96,64,w//2,h//2),
                     (96,64,w*2,h*2),(9,109,w*3,h*3),(180,11,w*3+1,h*3),
                     (3,4,41,127),(190,119,20,128),(97,64,4,4),(96,64,197,320)]:
            v,h1=draw(a,desc,rect,bg)
            u,h2=draw(b,desc,rect,bg)
            assert h1==h2 and u[:4]==b'BEGN' and u[-4:]==b'END!',(i,rect)
            m=pixels(v[4:-4])
            l=pixels(u[4:-4])
            if i not in ROBOT or np.array_equal(palA,palB):
                bad=palA[m]!=palB[l]
                assert not bad.any(),(i,desc,rect,bad.sum(),set(zip(m[bad],l[bad])))
            else:
                assert np.array_equal(m==0,l==0)
                diff+=int(np.any(palA[m]!=palB[l]))
            n+=1
    assert (diff>0)==(not np.array_equal(palA,palB))
    print(slot,n,'sprite renders,',diff,'changed robot renders across all poses',flush=True)


def level(file,ram,slot):
    # Same private input used for geometry and display, no saved table copy.
    r=Replay(file,ram)
    r.u.mem_map(0xa00000,0x20000)
    r.u.mem_map(0xc00000,65536)
    r.u.hook_add(UC_HOOK_MEM_READ,lambda uc,*args:uc.mem_write(0xa11100,b'\0\0'),
                 begin=0xa11100,end=0xa11100)
    for addr in [0x6e98,0x6e86,0x6738,0x150d8]:
        r.u.mem_write(addr,b'\x4e\x75')
    r.write(0x800,1)
    r.run(0x2360)
    r.run(0x2944)
    r.write(0x2606,slot)
    r.run(0x4832)
    return bytes(r.u.mem_read(0xffff305a,4000))


def world(old,new,ram,slot):
    ts=[T(f,ram) for f in (old,new)]
    grid=level(old,ram,slot)
    assert grid==level(new,ram,slot)
    rng=Random(153)
    choices=[((k%80)*256+128,(49-k//80)*256+128) for k,b in enumerate(grid)
             if not b and 0<k%80<79 and 0<k//80<49]
    cams=[(29*256+128,21*256+128-856,0),(7296,4224,154),(4480,384,12)]
    cams+=[(*rng.choice(choices),rng.randrange(512)*2) for _ in range(250)]
    for t,file in zip(ts,(old,new)):
        clean(t)
        t.write(0x800,1)
        t.write(0x2606,slot)
        t.write(0x1ba0,0)
        t.run(0x50f4)
        t.u.reg_write(UC_M68K_REG_D0,0)
        t.run(0x5122)
        pal=palette(Path(file).read_bytes(),slot)
        t.mem=bytearray(t.buf())
        assert t.mem[0x284c:0x286c]==pal[:32]
        assert t.mem[0x288e:0x289c]==pal[32:]
        t.p=np.array(struct.unpack('>16H',pal[:32]))
    assert ts[0].mem[0x288c:0x289c]==ts[1].mem[0x288c:0x289c]

    def compare(i,x,z,yaw,dith):
        for t in ts:
            t.mem[0x107]=dith
            t.mem[0x108]=(i&1)*255
            t.mem[0xf16]=((i>>1)&1)*255
            t.ram=bytes(t.mem)
            t.s=scene(t,2,x,z,yaw,32)
        a,b=ts
        delta=a.p[a.s]!=b.p[b.s]
        assert not delta.any(),(slot,i,x,z,yaw,dith,delta.sum(),set(zip(a.s[delta],b.s[delta])))
        assert np.array_equal(a.s==0,b.s==0)

    count=0
    cell=0x305a+at(40,36)
    for i,(yaw,k,d,dith) in enumerate(product((0,256),(0x84,0x85,0x86,0x87,0xa2,0xa4),
                                              (2,4,8,16,22,30),(255,0))):
        for t in ts:
            t.mem[cell]=k|(64 if yaw else 0)
        compare(i,(40*256+128)-(d*256 if yaw else 0),(36*256+128)-(0 if yaw else d*256),yaw,dith)
        for t in ts:
            a=t.rd(0x4fd8,4)&65535
            assert t.rd(a+2)==15 and t.rd(a+4,4)=={0xa2:0xe2c8,0xa4:0xe2be}.get(k,0xe378)
        count+=1
    for t in ts:
        t.mem[0x305a:0x305a+4000]=grid
    for i,(x,z,yaw) in enumerate(cams):
        for dith in (255,0):
            compare(i,x,z,yaw,dith)
    print(slot,count,'door tests and',len(cams)*2,'scenes match',flush=True)


def other_palettes(old,new,ram):
    a,b=(Replay(f,ram) for f in (old,new))
    changed=[]
    for camp,floor in product((0,1),range(16)):
        for t in (a,b):
            t.write(0x800,camp)
            t.write(0x2606,floor)
            t.run(0x50f4)
            t.p=bytes(t.u.mem_read(0xffff296c,48))
        change=[k for k in range(24) if a.p[2*k:2*k+2]!=b.p[2*k:2*k+2]]
        if change:
            changed.append((camp,floor))
            assert int.from_bytes(b.p[10:14],'big')==SIGNATURE
        expected=camp and (floor==9 or (floor in (7,8) and a.p!=b.p))
        assert change==([3,5] if expected else []),(camp,floor,change)
        assert int.from_bytes(a.p[10:14],'big')!=SIGNATURE
    assert changed in ([(1,9)],[(1,7),(1,8),(1,9)])
    for mode in range(1,5):
        a.u.reg_write(UC_M68K_REG_D0,mode)
        a.run(0x5122)
        assert a.rd(0x2856,4)!=SIGNATURE
    print('Normal palettes, 32 campaign/floor pairs',flush=True)


if __name__=='__main__':
    old,new,v37,ram=sys.argv[1:5]
    assert hashlib.sha256(Path(old).read_bytes()).hexdigest()==ORIGINAL
    other_palettes(old,new,ram)
    for slot in (7,8,9):
        world(old,new,ram,slot)
        sprites(old,new,v37,ram,slot)
