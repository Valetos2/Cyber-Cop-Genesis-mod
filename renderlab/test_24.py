"""38t24. test_24.py BASE23 NEW24 22.gs8 22.gs2 [23.gs0 23.gs1 23.gs2]
Requires private GST files or RAM snapshots. No game data stored here.
"""
import sys
import struct
import tempfile
from pathlib import Path
from types import SimpleNamespace
import numpy as np
from unicorn import UC_HOOK_MEM_READ, UC_HOOK_CODE
from unicorn.m68k_const import UC_M68K_REG_D3, UC_M68K_REG_D7, UC_M68K_REG_A0
from arena import at
import test_23 as prior
from test_23 import T,scene,read_ram,prep,use
from build_24 import build


def saves():
    prior.sram(SimpleNamespace(symbols={'save23':0x1e3424,'load23':0x1e348c}))
    t=T()
    t.u.mem_map(0xa00000,65536)
    t.u.hook_add(UC_HOOK_MEM_READ,lambda uc,*args:uc.mem_write(0xa11100,b'\0\0'),
                 begin=0xa11100,end=0xa11100)
    t.u.mem_write(0x200000,b'\xff'*16384)
    def data():return bytes(t.u.mem_read(0x200000,16384))
    for c in (0,1):
        t.write(0x800,c)
        for cheat in (0,255):
            t.write(0x270f,cheat,1)
            t.write(0x2700,0,1)
            t.write(0x2a26,250+cheat)
            first=data()
            t.run(0xf838e)
            assert (first==data())==bool(cheat)
            t.u.reg_write(UC_M68K_REG_D3,0xb1)
            t.u.reg_write(UC_M68K_REG_A0,0xffff7dca)
            t.write(0x7dca,0)
            before=data()
            t.run(0x8e9e)
            assert (before==data())==bool(cheat)
            assert t.rd(0x7dca)==0xb1 and t.rd(0x2700,1)==255
    print('Both campaign saves preserved, both lift transitions complete')


def supplies():
    for src,owner,count,panel in [(19,18,0x272e,0x8576),(21,20,0x272c,0x8476)]:
        for i in range(4):
            for other in (owner,owner|64,255):
                t=prep(src,other)
                t.write(count,i)
                t.write(0x202a,0x5694,4)
                use(t,8)
                assert t.rd(0x202a,4)==0x56a8
                t.run(0x72ac)
                ok=i<3 and other==owner
                assert t.rd(0x26b8,4)==(panel if ok else 0x2106)
                assert t.rd(count)==i and t.rd(0x21ba)==src
                if ok:
                    t.run(0x72ac)
                    t.run(panel)
                    assert t.rd(count)==3
    t=prep(6,0)
    t.run(0x72ac)
    assert t.rd(0x26ef,1) and t.rd(0x26b8,4)==0x2106 and t.rd(0x2a2e)==1
    for card in (False,True):
        for confirm in (False,True):
            t=prep(29,6,0)
            for p in (0x51bc,0x5122,0xdf6e,0x6738,0x6e86):
                t.u.mem_write(p,bytes.fromhex('4e75'))
            def choose(slot):
                t.write(0x2740,slot)
                t.write(0x21ba,t.rd(0x2f50+slot,1))
                t.write(0x202a,0x56a8,4)
            t.write(0x2a26,256)
            t.run(0x7b86)
            if card:
                t.run(0x72ac)
                t.run(0x7c42)
            choose(2)
            t.run(0x72ac)
            assert t.rd(0x26b8,4)==0x8680
            if confirm:t.run(0x72ac)
            else:t.write(4,127)
            t.run(0x8680)
            assert t.rd(0x26b8,4)==0x7c42 and bool(t.rd(0x26eb,1))==card
            t.write(4,255)
            t.run(0x7c42)
            assert (t.rd(0x2a26),t.rd(0x2a2e))==((130,127) if confirm else (256,1))
            choose(1)
            t.run(0x72ac)
            t.run(0x7c42)
            assert (t.rd(0x2a26)==512)==card
            if card:assert t.rd(0x2a2e)==127
    print('Refill, Chemicals, cable and terminal OK')


def psy():
    t=T()
    t.write(0x2a23,3,1)
    def activate(i):
        t.write(0x2a34,32)
        t.write(0x890,255,1)
        t.write(0x270a,255,1)
        t.write(0xf14,0,1)
        t.u.mem_write(0xffff0893,bytes(1+(i>>j&1) for j in range(3)))
        start=len(t.snd)
        t.run(0x1f9782)
        assert not t.rd(0x270a,1) and not t.rd(0x890,1) and t.rd(0xf3a,1)
        assert not t.rd(0x2a34)
        assert t.snd[start:]==[[47,51,51,44,47,51,44,47][i]]
        if i in (1,4,7):assert t.rd(0x28cc)=={1:0xccc,4:0x600,7:0x60}[i]
    for i in range(8):activate(i)
    for i in [5,6,5]:
        for _ in range(12):
            m=t.rd(0x2a23,1)
            activate(i)
            assert t.rd(0x2a23,1)==min(9,max(0,m+(1 if i==5 else -1)))
    print('PSI sounds, exit, flashes, Medical limits OK')


def clean(t):
    t.u.mem_write(0xffff305a,bytes(4000))
    t.u.mem_write(0xffff4468,bytes(0x4f7e-0x4468))
    t.u.mem_write(0xffff2f50,bytes([255])*52)
    for p,v,n in [(0x444c,0xb426,4),(0x441c,180,2),(0x2624,180,2),(0x4444,0,2),
                  (0x1a8,0,2),(0x1c0,70,2),(0x107,255,1),(0x108,255,1),
                  (0x2706,0,1),(0x260c,0,2),(0x443a,0,2),(0x26e4,0,2),
                  (0x26e8,0,2),(0x270a,0,1),(0x270e,0,1),(0x23b2,0,2)]:
        t.write(p,v,n)
    return bytearray(t.buf())


def jump():
    t=T()
    base=clean(t)
    base[0x444c:0x4450]=t.ram[0x444c:0x4450]
    def sim(tile,actions,high=False,move=13):
        base[0x305a+at(28,24)]=tile
        t.u.mem_write(0xffff0000,bytes(base))
        for p in (0x441a,0x2622):t.write(p,28*256+128)
        for p in (0x441e,0x2626):t.write(p,24*256+128 if high else 21*256)
        for p in (0x441c,0x2624):t.write(p,399 if high else 110)
        t.write(0x800,1)
        t.write(0x243e,0)
        prev=255
        arr=[]
        for i in range(43):
            for pc in actions.get(i,[]):t.run(pc)
            key=254 if i<move else 255
            t.write(4,key)
            t.write(6,prev)
            prev=key
            for pc in (0x3b46,0xac1e,0x3b7c,0xb428):t.run(pc)
            assert t.rd(0x2624)<=511
            arr.append(t.rd(0x441c))
        return arr
    j=[0x9dea,0x9dbe]
    for tile,top in [(0x99,223),(0x91,239),(0x94,239),(0x8a,219),(0x8b,110),(0x9d,187),(0x9e,187)]:
        ys=sim(tile,{8:j,23:j})
        assert ys[22]==ys[-1]==top and max(ys)==top+150,(tile,ys)
    for tile,top in [(0x95,279),(0x93,343),(0x8f,291)]:
        ys=sim(tile,{12:j},True,0)
        assert ys[11]==ys[-1]==top and max(ys[12:])==402
    assert sim(0x99,{8:j},move=41)[-1]==110
    assert sim(0x99,{1:[0x6a54]})[-1]==260
    assert sim(0x99,{1:[0x7b64]})[-1]==110
    assert sim(0x99,{1:[0x7b64],4:j})[-1]==260
    print('Landing, second jump, ceiling, edge, beam, jet and levitation OK')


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
                    assert abs(yy.max()-(57+int(180//d)))<=1,(typ,d,yy.max())
    print('Nine enemy types, floor, range, opaque walls and targeting OK')


def stripes(paths):
    for j,path in enumerate(paths[:2]):
        t=T(ram=path)
        seen=set()
        def shade(u,p,*args):
            k=t.rd(0x2690)
            if k<=6:
                seen.add(k)
                trial=u.reg_read(UC_M68K_REG_D7)&65535
                assert trial==next(a for a in range(k+1,8) if t.rd(0x284c+2*a)!=t.rd(0x284c+2*k))
        t.u.hook_add(UC_HOOK_CODE,shade,begin=0xf03c0,end=0xf03c0)
        scene(t)
        assert {3,5}<=seen
    if len(paths)==3:
        t=T(ram=paths[2])
        use(t,8)
        assert t.rd(0x202a,4)==0x56a8
        print('GS0, GS1, GS2 palette and Use OK')


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as td:
        paths=[]
        for i,p in enumerate(sys.argv[3:]):
            f=Path(td)/str(i)
            f.write_bytes(read_ram(p))
            paths.append(f)
        prior.RAM8,prior.RAM2=paths[:2]
        target=Path(td)/'out.bin'
        build(sys.argv[1],target)
        assert target.read_bytes()==Path(sys.argv[2]).read_bytes()
        saves()
        supplies()
        psy()
        jump()
        prior.breach()
        prior.world()
        render()
        stripes(paths[2:])
