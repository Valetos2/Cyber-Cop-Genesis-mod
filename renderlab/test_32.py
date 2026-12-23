"""test_32.py 31.bin 32.bin 29.gs0 29.gs1. GST or 64 KiB big endian RAM."""
from test_24 import T,clean,scene,at
from test_20 import palettes
from build_31 import open_air
from test_23 import read_ram
from unicorn.m68k_const import UC_M68K_REG_A7
import struct,sys
import numpy as np
from pathlib import Path
src,dst,gs0,gs1=map(Path,sys.argv[1:5])
from visibility_16 import floors

def machines(path):
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        ram=Path(td)/'frame.bin'
        ram.write_bytes(read_ram(path))
        return [T(f,ram) for f in (src,dst)]

def cards():
    orig=src.read_bytes()
    assert palettes(orig)==palettes(dst.read_bytes())
    for b in palettes(orig):
        p=struct.unpack('>16H',b)
        assert p[8]==0x2e and p[14] in (0x8e,0x6c) and p[15]==0xee
        assert not set(p[2:8])&{p[8],p[14],p[15]}
    print('32 original palettes, no collisions with grey ramp')
    both=machines(gs1)
    r=clean(both[0])
    for t in both:
        for flag in [0,64]:
            t.u.mem_write(0xffff0000,bytes(r))
            t.inventory(18,29+flag,20)
            for addr,val in [(0x2740,1),(0x21ba,29+flag),(0x26e0,0xff00),(0x441c,100),(0x4440,100),
            (0x441a,10368),(0x441e,9344),(0x2622,10368),(0x2626,9344)]:
                t.write(addr,val)
            t.run(0x6cb2)
            assert [v for v in t.buf()[0x305a:0x305a+4000] if v]==[0x26+flag]
    print('Normal and damaged card drop through $6CB2 OK')
    n=0
    for item in [0x26,0x66,0xa6,0xe6]+[i for i in range(0x25,0x40) if i!=38]:
        r[0x305a+at(40,36)]=item
        for dist in [1.25,2.5,4,8,12,16,20,23]:
            for t in both:
                struct.pack_into(">H",r,0x1a8,85 if dist<2 else 0)
                struct.pack_into(">H",r,0x1c0,155 if dist<2 else 70)
                t.ram=bytes(r)
            a,b=[scene(t,0,10368,int((36.5-dist)*256),0) for t in both]
            if item&63==38:
                assert np.array_equal(a>0,b>0),(item,dist)
                assert np.array_equal(np.array([0,1,1,8,14,15,15,7])[a],b),(item,dist)
                if dist<5:assert (b==15).any()
            else:assert np.array_equal(a,b),(item,dist)
            n+=1
    print(n,'item renders OK')

def yard():
    both=machines(gs0)
    n=0
    for camp,floor,grid in floors(src.read_bytes()):
        if floor!=6:continue
        mask=open_air(grid)
        assert mask==src.read_bytes()[0x3dbd1a+500*camp:0x3dbd1a+500*(camp+1)]

        def ext(i):return (mask[i>>3]>>(i&7))&1
        doors=[(i,k)for i,c in enumerate(grid)if c in (0x84,0xc4) for k in (-80,80,-1,1) if ext(i+k)]
        assert len(doors)==[5,10][camp]
        base=clean(both[0])
        base[0x305a:0x305a+4000]=grid
        for addr,val in [(0x800,camp),(0x2606,6),(0x1ba0,65535),(0x1a8,-32),(0x1c0,38),(0x2624,224)]:
            struct.pack_into('>H',base,addr,val&65535)
        for index,(pos,k) in enumerate(doors):
            u,v,yaw={-80:(0,1,0),80:(0,-1,512),1:(1,0,256),-1:(-1,0,768)}[k]
            cx,cz=pos%80*256+128,(49-pos//80)*256+128
            for side in (-1,1):
                changed=0
                for m in (0,1):
                    for phase in range(4):
                        base[0x305a+pos]=grid[pos]+phase
                        for t in both:t.ram=bytes(base)
                        a,b=[scene(t,m,cx+side*u*272,cz+side*v*272,yaw if side<0 else (yaw+512)%1024)for t in both]
                        assert both[1].rd(0xf96)==((1<<index) if phase else 0)
                        assert both[1].u.reg_read(UC_M68K_REG_A7)==0xfffffe04
                        if not phase:assert np.array_equal(a,b)
                        diff=(a!=b)
                        if side<0:assert (a[diff]==0).all() and set(b[diff])<={4,5,6,7}
                        else:assert (b[diff]==0).all() and set(a[diff])<={4,5,6,7}
                        changed+=int(diff.sum())
                        n+=1
                print(camp,cx//256,cz//256,side,changed)
                assert changed>0
            base[0x305a+pos]=grid[pos]
        for pos,k in doors:base[0x305a+pos]+=3
        both[1].ram=bytes(base)
        scene(both[1],0,5*256+128,29*256+128,256)
        assert both[1].rd(0xf96)==(1<<len(doors))-1
    print(n,'views compared, both campaigns, two modes and two sides. All open flags OK')

def init(t,c,n,x,z,grid,base):
    t.u.mem_write(0xffff0000,bytes(base))
    t.write(0x2a38,n)
    t.write(0x2712,255,1)
    t.run(0x29f6)
    t.run(0x3f02)
    t.u.mem_write(0xffff305a,bytes(grid))
    h=t.rd(0x4440)
    for k,v in [(0x800,c),(0x2606,6),(0x441a,x),(0x2622,x),(0x441e,z),(0x2626,z),
    (0x260c,512),(0x443a,512),(0x221a,0),(0x243e,0),(0x443c,0),(0x4444,0),
    (0x441c,h+169),(0x2624,h*2+169),(0x1ba0,65535)]:
        t.write(k,v)
    return h

def stage(t,move=0,j=2,n=18):
    ys=[]
    for i in range(n):
        if i==j:
            t.run(0x9dea)
            t.run(0x9dbe)
        if i==j+1:t.run(0x9dc6)
        t.write(6,t.rd(4))
        t.write(4,254 if i<move else 255)
        for pc in (0x3b46,0xac1e,0x3b7c,0xb428,0x3eb0,0x3e3a,0x4ae8,0xdf6a,0x4584,0xcf72):t.run(pc)
        ys.append((t.rd(0x441c),t.rd(0x2624)))
    return ys

def peaks():
    t=machines(gs0)[1]
    base=clean(t)
    count=0
    for c,f,grid in floors(src.read_bytes()):
        if f!=6:continue
        mask=open_air(grid)
        for idx,v in enumerate(grid):
            if v!=149 or not mask[idx>>3]&(1<<(idx%8)):continue
            x,z=idx%80,49-idx//80
            count+=1
            for n in range(6):
                h=init(t,c,n,x*256+128,z*256+128,grid,base)
                ys=stage(t)
                assert max(ys)==(319+h,319+2*h) and ys[-1][0]==169+h,(c,x,z,n,ys)
        for x,z in [(3,29),(6,29)]:
            assert not (mask[at(x,z)>>3]&(1<<(at(x,z)%8)))
            modified=bytearray(grid)
            modified[at(x,z)]=149
            for n in range(6):
                h=init(t,c,n,x*256+128,z*256+128,modified,base)
                ys=stage(t)
                assert max(ys)==(512-h,511) and ys[-1][0]==169+h,(c,x,z,n,ys)
    assert count==37
    print(count,'outdoor barrels x six profiles, indoor and threshold clamps OK')

def psi():
    old,t=machines(gs1)
    for machine in (old,t):
        machine.write(0xf14,0,1)
        machine.u.mem_write(0x7104,b'\x4e\x75')
        for n,speed in enumerate([32,32,20,25,20,32]):
            if machine is old:speed=32
            machine.write(0x2a38,n)
            machine.write(0x2a34,0)
            machine.write(0xf98,0)
            times={}
            for tick in range(1,3400):
                machine.write(0x29ac,tick&255)
                machine.run(0x32e0)
                value=machine.rd(0x2a34)
                assert value==min(32,tick*speed//2048),(n,tick,value)
                times.setdefault(value,tick)
            if machine is t:print('profile',n,'+1, 30 and 32',times[1],times[30],times[32])
            machine.write(0xf14,255,1)
            machine.write(0x2a34,5)
            machine.run(0x32e0)
            assert machine.rd(0x2a34)==32
            machine.run(0x1aaa12)
            assert machine.rd(0x2a34)==32
            machine.write(0xf14,0,1)
            machine.run(0x1aaa12)
            assert not machine.rd(0x2a34)
            if machine is t:assert not machine.rd(0xf98)
            for steps in (0,1,63,64,127,128,129,163,164,204,205,256,512,1024,1920,2048,3968,4096,5079,5080,6349,6500,32767):
                for start in (0,15,30,31,32):
                    machine.write(0x20e4,steps*2)
                    machine.write(0x2a2a,100)
                    machine.write(0x2a34,start)
                    machine.run(0x70be)
                    assert machine.rd(0x2a2a)==min(512,100+16*(steps//64))
                    assert machine.rd(0x2a34)==min(32,start+min(31,steps*speed//4096)),(steps,n,start,machine.rd(0x2a34))
    print('Regeneration, cheat, spending, sleep and Energy OK')

def labels():
    from unicorn import UC_HOOK_CODE
    from unicorn.m68k_const import UC_M68K_REG_D3,UC_M68K_REG_D7,UC_M68K_REG_A5
    captures=[]

    def label(u,pc,*_):
        addr=u.reg_read(UC_M68K_REG_D3)&65535
        n=1+(u.reg_read(UC_M68K_REG_D7)&65535)
        assert 1<=n<=11 and 0xe91e<=addr<=0xe93a-2*(n-1)
        captures.append((addr,bytes(u.mem_read(u.reg_read(UC_M68K_REG_A5),n))))
    old,new=machines(gs1)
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
    for flag in (0,64):
        for i in range(35):
            for n in range(128 if i<5 else 4 if i in gauges else 1):
                addr,text=draw(old,i|flag,n)
                if i in (18,20):text=text[:-1]+b' '+text[-1:]
                assert draw(new,i|flag,n)==(addr,text)
                count+=1
    print(count,'item label layouts OK')
if __name__=='__main__':
    labels()
    psi()
    cards()
    yard()
    peaks()
