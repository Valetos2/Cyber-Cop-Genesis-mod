"""Replay world drawing against a *private*, big endian 64K lab RAM capture."""
from pathlib import Path
import sys
from collections import Counter
from unicorn import UC_HOOK_CODE
from unicorn.m68k_const import UC_M68K_REG_PC, UC_M68K_REG_A7
from verify_ui import machine
from arena import DOORS,at


class Replay:
    def __init__(self,rom,ram):
        self.ram = Path(ram).read_bytes()
        assert len(self.ram) == 65536
        self.u = machine(rom)
        self.calls = Counter()
        for addr in [0x4c86,0xd18c,0xbe68,0xb474,0xb6fc,0xe4d0,0x3b88,0x1a3000,0x3bfc]:
            self.u.hook_add(UC_HOOK_CODE, self.note, begin=addr, end=addr)

    def note(self,u,pc,size,user):
        self.calls[hex(pc)] += 1

    def write(self,offset,v,n=2):
        self.u.mem_write(0xffff0000+offset,(v % (1 << (8*n))).to_bytes(n,'big'))

    def rd(self,offset,n=2):
        return int.from_bytes(self.u.mem_read(0xffff0000+offset,n),'big')

    def run(self,pc):
        self.u.reg_write(UC_M68K_REG_A7,0xfffffe00)
        self.write(0xfe00,0x1efff0,4)
        try:
            self.u.emu_start(pc,0x1efff0,count=400000)
            assert self.u.reg_read(UC_M68K_REG_PC)==0x1efff0
        except Exception as e:
            raise RuntimeError(hex(pc),hex(self.u.reg_read(UC_M68K_REG_PC))) from e

    def scene(self,mode=0,x=14*256+128,z=12*256+128,yaw=0,pitch=0,doors=0,dirty=0,reach=16):
        self.u.mem_write(0xffff0000,self.ram)
        self.calls.clear()
        for a,v in [(0xf00,mode),(0x2622,x),(0x2626,z),(0x441a,x),(0x441e,z),
                    (0x260c,yaw),(0x443a,yaw),(0x1a8,pitch),(0x1c0,70+pitch),(0x23b0,-1)]:
            self.write(a,v)
        self.write(0xf08,dirty,1)
        self.write(0xf0c,reach<<8)
        for i,q in enumerate(DOORS):
            self.write(0x305a+at(*q),0 if doors>>i&1 else 0x84,1)
        for pc in (0x3b46,0x3b7c,0x4ae8,0xb428,0x3eb0,0x3e3a,0xdf6a,0x4584,0xcf72):
            self.run(pc)
        self.calls['list']=(self.rd(0x4fd4,4)-0xffff4fd8)//4
        return bytes(self.u.mem_read(0xffff8934,12288))


def gallery(r):
    from arena import XS,ZS,layout
    from random import Random
    clean = r.ram
    pics = set()
    for dist in (16,20,24):
        x = 0x2080
        ref = r.scene(0,x,reach=dist)
        pics.add(ref)
        assert all(r.scene(m,x,reach=dist)==ref for m in (1,2,3))
        print('gallery',dist,'projection calls V1',r.calls['0x4c86'])
        # A dropped item in a previously empty cell: live in the near
        # stream, excluded from the wall-only extension.
        for z,near in ((16,True),(29,False)):
            k = 0x305a+at(32,z)
            assert clean[k]==0
            r.ram = clean[:k]+bytes([0x2a])+clean[k+1:]
            a = r.scene(0,x,reach=dist)
            assert r.calls['0xb6fc']==int(near)
            assert r.scene(2,x,reach=dist)==a and (a!=ref)==near
            assert r.calls['0xb6fc']==int(near)
            r.ram = clean
    assert len(pics)==3

    grid = layout()
    empty = [(x,z) for z in ZS for x in XS if not grid[at(x,z)] and 6<x<42 and 8<z<36]
    rng = Random(601)
    for i in range(1250):
        x,z = rng.choice(empty)
        y = rng.randrange(512)*2
        p = rng.choice([0,0,40,80,-80,-40,100,-100])
        a = (x*256+rng.randint(48,208),z*256+rng.randint(48,208),y,p,rng.randrange(4))
        m = int(p!=0)
        dist = rng.choice([16,20,24,20,24])
        ref = r.scene(m,*a,reach=dist)
        assert r.calls['list']<=170 and r.rd(0x5724,4)<=0xffff6bc8
        assert r.scene(m+2,*a,reach=dist)==ref, (i,a,dist)
        assert r.calls['list']<=170 and r.rd(0x5724,4)<=0xffff6bc8
    print('1250 range pairs and pickup checks OK')


def verify(r):
    from random import Random
    from arena import layout
    from unicorn.m68k_const import UC_M68K_REG_D3,UC_M68K_REG_D4,UC_M68K_REG_A4

    assert r.ram[0x026c:0x026e] == b'\x01\x00'
    assert r.ram[0x3a18] == r.ram[0x38d8] == 0x84
    # Compare 12288 bytes, *before* timing text and the aiming sprite.
    for doors in (0,1,2,3):
        for m in range(4):
            pic = r.scene(mode=m,doors=doors)
            if m==0:
                ref = pic
                calls = r.calls['0x4c86']
            assert pic == ref and any(pic)
            if m==2:
                assert r.calls['0x4c86'] < calls
                print('doors',doors,'project calls',calls,'->',r.calls['0x4c86'])

    rng = Random(527)
    grid = layout()
    for i in range(600):
        while True:
            x,z = rng.randint(7,21),rng.randint(9,26)
            if not grid[at(x,z)]:
                break
        yaw = rng.randrange(512)*2
        p = rng.choice([0,0,40,80,-80,-40])
        a = (x*256+rng.randint(48,208),z*256+rng.randint(48,208),yaw,p,rng.randrange(4))
        m = int(p!=0)
        ref = r.scene(m,*a)
        test = r.scene(m+2,*a)
        assert ref == test and not r.calls['0x3b88'], (i,a)
    print('600 visibility pairs OK')
    gallery(r)
    # A and B here compare geometry modes, not two visibility algorithms.
    for p in (-100,-80,40,100):
        a,b = (r.scene(m,yaw=64,pitch=p) for m in (2,3))
        assert a != b and r.calls['0x1a3000']

    # Verify the original animation side effects, including two doors in
    # one view. 5,6,7 count down even behind the other closed door.
    for a in range(0x84,0x88):
        for b in range(0x84,0x88):
            for m in (0,2):
                r.scene(m)
                r.write(0x3a18,a,1)
                r.write(0x38d8,b,1)
                r.run(0x3b46)
                r.run(0x3b7c)
                assert [r.rd(j,1) for j in (0x3a18,0x38d8)] == [max(0x84,c-1) for c in (a,b)]
    print('door timers OK')
    r.scene(3,reach=24)
    n = at(13,18)
    assert r.rd(0x305a+n,1) == 0x81
    for reg,value in [(UC_M68K_REG_A4,0xffff305a+n),(UC_M68K_REG_D3,13),(UC_M68K_REG_D4,31)]:
        r.u.reg_write(reg,value)
    r.run(0x9784)
    assert r.rd(0x305a+n,1) == 0 and r.rd(0xf00)==1 and r.rd(0xf08,1)
    assert r.rd(0xf0c)==0x1000
    r.calls.clear()
    r.run(0x3b46)
    r.run(0x3b7c)
    assert r.calls['0x3b88'] and r.calls['0x3bfc']==224
    print('terrain destruction and fallback OK')


if __name__ == '__main__':
    verify(Replay(*sys.argv[1:3]))
