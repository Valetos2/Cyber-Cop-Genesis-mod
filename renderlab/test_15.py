from verify_ui import draw,machine
from test_14 import draw as world
from probe import Replay
from arena import at
from unicorn import UC_HOOK_CODE
from unicorn.m68k_const import UC_M68K_REG_A4,UC_M68K_REG_D3,UC_M68K_REG_D4
from random import Random
import sys
import numpy as np
def slider(before,after):
    a,b=machine(before),machine(after)
    def frame(u,mouse,sel=15,state=0):
        u.mem_write(0xffff0f18,bytes([state]))
        return np.frombuffer(draw(u,0,sel,mouse),np.uint8).reshape(24,128,4)
    for state in (0,255):
        orig=frame(a,0,state=state)
        for mouse in (1,2):
            smeared=frame(a,mouse,state=state)
            fixed=frame(b,mouse,state=state)
            print('slider',state,mouse,'differences before/after',np.sum(smeared[:21]!=orig[:21]),np.sum(fixed[:21]!=orig[:21]))
            assert np.array_equal(fixed[:21],orig[:21])
        assert not np.array_equal(frame(b,2,10)[:21,112:],frame(b,1,14)[:21,112:])
    print('both states, with and without mouse; actual slider still present')


def sentinel(rom):
    from unicorn.m68k_const import UC_M68K_REG_A1,UC_M68K_REG_A7
    u=machine(rom)
    for pc in (0xb87e,0xcefa,0xcf6a):
        for addr in (0xffff6bc8-44,0xffff6bc8):
            u.reg_write(UC_M68K_REG_A1,addr)
            u.reg_write(UC_M68K_REG_A7,0xfffffe00)
            u.mem_write(0xfffffe00,bytes.fromhex('001efff0'))
            u.mem_write(addr,bytes.fromhex('ffff6c22'))
            u.emu_start(pc,0x1efff0,count=20)
            assert u.mem_read(addr,4)==bytes.fromhex('ffff6c22' if addr==0xffff6bc8 else 'ffff0000')
    print('3 marker writers, last and penultimate record OK')


def distance(s):
    ram=bytearray(s.ram)
    ram[0x26c:0x26e]=bytes(2)
    ram[0x305a:0x305a+4000]=bytes(4000)
    for y,dx,dz in [(0,0,1),(256,1,0),(512,0,-1),(768,-1,0)]:
        x,z=36,(38 if dz<0 else 10)
        for d in (26,30):
            k=0x305a+at(x+d*dx,z+d*dz)
            for r in (24,28,32):
                def view(value):
                    ram[k]=value
                    s.ram=bytes(ram)
                    return world(s,2,256*x+128,256*z+128,y,0,r)
                a=view(0)
                assert a==view(0x2a)
                assert (a!=view(0x81))==(r>d)
                ram[k]=0
    print('24 cardinal range cases including dropped items OK')


def blast(s):
    s.ram=s.ram[:0x26c]+bytes([1,2])+s.ram[0x26e:]
    initial=s.ram
    for distance in (16,20,24,28,32):
        s.ram=initial
        args=(3456,3200,0,0)
        orig=s.scene(3,*args,reach=distance)
        n=at(13,18)
        assert s.rd(0x305a+n,1)==129
        for reg,value in [(UC_M68K_REG_A4,0xffff305a+n),(UC_M68K_REG_D3,13),(UC_M68K_REG_D4,31)]:
            s.u.reg_write(reg,value)
        s.run(0x9784)
        assert not s.rd(0x305a+n,1) and s.rd(0xf08,1)
        assert s.rd(0xf00)==3 and s.rd(0xf0c)==distance*256
        s.ram=s.ram[:0x305a]+bytes(s.u.mem_read(0xffff305a,4000))+s.ram[0x305a+4000:]
        new=s.scene(3,*args,dirty=255,reach=distance)
        ref=s.scene(1,*args,dirty=255,reach=distance)
        assert new!=orig and new==ref
    print('5 lab blast distances OK')


def compare(i,s):
    # For the V0 reference only, move the 44-byte records to extra
    # emulator memory. Without culling the physical buffer may fill up
    # earlier, making V0 miss a wall which is actually visible in V1.
    s.u.mem_map(0xffef0000,65536)
    def redir(u,p,k,obj):s.write(0x5724,0xffef0000,4)
    rng=Random(87)
    choices=[((k%80)*256+128,(49-k//80)*256+128) for k,b in
             enumerate(s.ram[0x305a:0x305a+4000])
             if not b and 0<k%80<79 and 0<k//80<49]
    for j in range(144):
        x,z=rng.choice(choices) if j>=12 else ((0x680,0x2b94) if i<2 else (0xe80,0xc94))
        params=(x,z,rng.randrange(1024)&~1,rng.choice((0,-42,68,33)),rng.choice((28,32)))
        hook=s.u.hook_add(UC_HOOK_CODE,redir,begin=0x3b7c,end=0x3b7c)
        ref=world(s,j%2,*params)
        s.u.hook_del(hook)
        assert ref==world(s,2+j%2,*params),(i,j,params)
        assert s.rd(0x5724,4)<=0xffff6bc8 and s.rd(0x4fd4,4)<=0xffff51e8
        assert 0xffff6bcc<=s.rd(0x6bc8,4)<=0xffff7c98
    print('map',i,144,'identical culling pairs')


if __name__=='__main__':
    source,current,ram=sys.argv[1:4]
    slider(source,current)
    sentinel(current)
    distance(Replay(current,ram))
    blast(Replay(current,ram))
    for i,path in enumerate(sys.argv[4:]):compare(i,Replay(current,path))
