"""Genesis 38t23. Usage: test_23.py BASE22 NEW23 SAVE.gs8 SAVE.gs2
Use local GST saves from test22, or the corresponding 64 KiB big endian RAM.
The tests substitute sound, DMA and VBlank. Test the live pad in gx_23.py.
"""
import hashlib
import sys
import tempfile
from itertools import product
from pathlib import Path
from unicorn import UC_HOOK_CODE, UC_HOOK_MEM_READ
from unicorn.m68k_const import UC_M68K_REG_PC, UC_M68K_REG_A7

from build_23 import build
from probe import Replay
from check_seams import pixels


def read_ram(path):
    data = Path(path).read_bytes()
    if len(data) == 65536:
        return data
    assert len(data) >= 0x12478
    return data[0x2478:0x12478]


class T(Replay):
    def __init__(s,file=None,ram=None):
        super().__init__(file or sys.argv[2],ram or RAM8)
        s.u.mem_write(0xffff0000,s.ram)
        s.u.mem_map(0xa10000,65536);s.u.mem_map(0xc00000,65536)
        s.snd=[]
        def cb(u,p,*_):
            if p==0x150d8:s.snd.append(s.rd(0x7d1c))
            sp=u.reg_read(UC_M68K_REG_A7)
            u.reg_write(UC_M68K_REG_PC,int.from_bytes(u.mem_read(sp,4),'big'))
            u.reg_write(UC_M68K_REG_A7,sp+4)
        for a in [0x249c,0x1646,0x2930,0x4d18,0x150b4,0x150d8,0x8f24,0x9342,0x7994]:
            s.u.hook_add(UC_HOOK_CODE,cb,begin=a,end=a)
        for a,n in [(0x29ba,4),(0x216e,4),(0x2150,28),(0x2701,1),(0x26e2,1),(0x2715,1),(0x200,2),(0x1a0,2),(0x226,2),(0x274,2),(0x890,6)]:
            s.u.mem_write(0xffff0000+a,bytes(n))
        s.write(4,255);s.write(6,255);s.write(0x26b8,0x2106,4)
    def buf(s):return bytes(s.u.mem_read(0xffff0000,65536))
    def inventory(s,*lst):
        s.u.mem_write(0xffff2f50,bytes(lst).ljust(52,b'\xff'))
        s.write(0x2740,0);s.write(0x21ba,lst[0]);s.write(0x270a,255,1);s.write(0x202a,0x56a8,4)


def sram(a):
    def run(t,n):t.run(a.symbols[n])
    t=T()
    t.u.mem_write(0x200000,b'\xff'*16384)
    def stored():return bytes(t.u.mem_read(0x201fd9,20))[::2]
    for dist,dith,lines,lights in product(range(16,33,4),range(5),range(4),[0,255]):
        t.write(0xf12,dist<<8);t.write(0x107,int(dith==0)*255,1);t.write(0x120,max(0,dith-1),1)
        t.write(0x108,(lines&1)*255,1);t.write(0xf16,(lines>>1)*255,1);t.write(0x856,lights,1)
        run(t,'save23')
        assert stored()==bytes([83,dist,dist^255,dith,dith^255,lines,lines^255,lights,lights^255,167]),stored()
        t.write(0xf10,255,1);t.write(0x107,75,1);t.write(0x108,99,1);t.write(0xf16,99,1);t.write(0xf12,18);t.write(0x856,77,1)
        run(t,'load23')
        assert not t.rd(0xf10,1) and t.rd(0xf12)==dist<<8
        assert t.rd(0x107,1)==(dith==0)*255 and (not dith or t.rd(0x120,1)==dith-1)
        assert t.rd(0x108,1)==(lines&1)*255 and t.rd(0xf16,1)==(lines>>1)*255 and t.rd(0x856,1)==lights
    print('200 settings OK')
    good=stored()
    t.u.mem_map(0xa00000,65536)
    t.u.hook_add(UC_HOOK_MEM_READ,lambda uc,*args:uc.mem_write(0xa11100,b'\0\0'),begin=0xa11100,end=0xa11100)
    for c in [0,1]:
        t.write(0x800,c);t.run(0xf838e)
        assert stored()==good
        print(c,bytes(t.u.mem_read(0x200001+0x2000*c,16))[::2].hex(),stored().hex())
    t.u.mem_write(0x201fdf,b'\x08');run(t,'load23')
    assert t.rd(0xf12)==0x1800 and t.rd(0x107,1)==255 and t.rd(0x108,1)==t.rd(0x856,1)==t.rd(0xf16,1)==0
    print('damage OK')


def use(t,k): t.write(6,255);t.write(4,255-k); t.run(0x53ea)
def prep(*args):
    t=T();t.inventory(*args);t.write(0x26f3,255,1);t.write(0x26f5,0)
    t.write(0x26ae,2);t.write(0x2a2e,1)
    t.write(0x272c,0,4)
    return t

def controls():
    for k,node in [(4,0x5694),(8,0x56bc)]:
        t=prep(13,0)
        use(t,16)
        assert t.rd(0x26e4,1) and t.rd(0x202a,4)==0x56a8
        t.write(6,239)
        t.write(4,255-k)
        t.run(0x53ea)
        assert t.rd(0x202a,4)==node

    t=prep(13,0)
    t.write(0x891,1,1)
    t.write(0x2a34,32)
    use(t,16)
    assert t.rd(0x890,1) and t.rd(0x891,1)==2 and t.snd==[42]
    use(t,2)
    assert t.rd(0x891,1)==4
    for item in (5,9,10):
        for view in (0x8a74,0x8680,0x8476,0x87c8,0x2106):
            t=prep(item,0)
            t.write(0x26b8,view,4)
            t.write(0x26e2,255 if view==0x2106 else 0,1)
            t.run(0x72ac)
            assert t.rd(0x26b8,4)==view and t.rd(0x2f50,1)==item and not t.snd
    t=prep(24,0)
    t.run(0x72ac)
    assert t.rd(0x2f50,1)==24

    for item in (25,26,27):
        t=prep(item,28,25,26,27)
        t.run(0x72ac)
        assert t.rd(0x26b8,4)==0x87c8 and t.rd(0x2178,4)==0x792f4
        assert t.rd(0x217e)==(item-25)*10
    for item,owner,view,gauge in [(19,18,0x8576,0x272e),(21,20,0x8476,0x272c),(6,2,0x8680,0x2a2e)]:
        for other in (13,owner|64,owner):
            t=prep(item,other)
            if other==owner:
                t.write(gauge,127 if item==6 else 1)
            t.run(0x72ac)
            assert t.rd(0x26b8,4)==0x2106 and t.rd(0x2f50,1)==item
        t=prep(item,owner)
        for pc in (0x51bc,0x5122,0xdf6e,0x6738,0x6e86):
            t.u.mem_write(pc,bytes.fromhex('4e75'))
        t.run(0x72ac)
        assert t.rd(0x26b8,4)==view and t.rd(0x21ba)==item
        t.run(0x72ac)
        t.run(view)
        assert t.rd(0x26b8,4)==0x2106 and t.rd(gauge)==(127 if item==6 else 3)
        if item==6:
            t.write(0x14e,166,1)
            for raw,queued,pad,latch in [(239,16,255,255),(239,0,255,255),(255,16,255,0),(239,16,239,0)]:
                t.write(0x140,raw)
                t.write(0x148,queued)
                t.run(0xf9248)
                assert t.rd(4)==pad and t.rd(0xf3a,1)==latch
    print('Use, refill, PSI, Scanman, restrictions and gun latch OK')


def breach():
    t=T()
    i=t.rd(0x2606)<<12
    for (z,view,r) in [(25,0,24),(25,512,24),(35,0,24),(15,0,24),(10,0,24),(49,0,24),(49,0,32),(25,256,24),(25,0,20)]:
        t.u.mem_write(0xffff0000,t.ram)
        x=28
        for a,v in [(0x1ba0,i|((49-z)*80+x)),(0x260c,view),(0x443a,view),(0x2622,7296),(0x2626,11*256+128),(0x441e,11*256+128),(0x441a,7296),(0xf0c,r*256),(0xf00,2)]:t.write(a,v)
        t.run(0x3b46);t.run(0x3b7c)
        assert bool(t.rd(0xe84,1))==((z,view,r) in {(25,512,24),(49,0,24),(25,256,24)})
    print("Breach mask OK")


def scene(t,m=2,x=None,z=None,yaw=None,reach=24):
    t.u.mem_write(0xffff0000,t.ram)
    for key,value in ((0x260c,yaw),(0x443a,yaw),(0xf00,m),(0xf0c,reach<<8),(0x2622,x),(0x441a,x),(0x2626,z),(0x441e,z),(0x2240,0),(0x23b0,-1)):
        if value!=None:t.write(key,value)
    for entry in (0x3b46,0x3b7c,0xb428,0x3eb0,0x3e3a,0x4ae8,0xdf6a,0x4584,0xcf72):
        t.run(entry)
    return pixels(t.buf()[0x8934:0xb934])

def world():
    t=T(ram=RAM2)
    for angle in (176,184,188,190,191,192,193,194,196,200,208):
        a,b=[scene(t,m,yaw=angle) for m in (2,0)]
        assert (a==b).all()
        if angle==192:
            assert hashlib.sha256(a.tobytes()).hexdigest().startswith('3f6c4a480e83388e')
    t=T()
    for z in range(17,41):
        for m in (0,2):
            a=scene(t,m,7296,z*256+128,0)
            assert a[66,96]==9,(m,z)
    print("GS2 and GS8 OK")


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as td:
        RAM8,RAM2=[Path(td)/name for name in ('8.ram','2.ram')]
        for p,arg in zip((RAM8,RAM2),sys.argv[3:5]):
            p.write_bytes(read_ram(arg))
        target=Path(td)/'out.bin'
        patch=build(sys.argv[1],target)
        assert target.read_bytes()==Path(sys.argv[2]).read_bytes()
        sram(patch)
        controls()
        breach()
        world()
