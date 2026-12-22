"""38t29. test_29.py 38t28.bin 38t29.bin 22.gs8 (or 64 KiB RAM)."""
import sys
import tempfile
from pathlib import Path
from itertools import product
from unicorn import UC_HOOK_CODE
from unicorn.m68k_const import (UC_M68K_REG_D3, UC_M68K_REG_D7,
                               UC_M68K_REG_A5, UC_M68K_REG_A7, UC_M68K_REG_A0)
import test_23 as prior
from test_visual_29 import T, read_ram, graphics, profiles, first, A, P, RAM, floors
from visual_29 import edits
from build_29 import build

def labels():
    captures=[]
    def label(u,pc,*_):
        addr=u.reg_read(UC_M68K_REG_D3)&65535
        n=1+(u.reg_read(UC_M68K_REG_D7)&65535)
        assert 1<=n<=11 and 0xe91e<=addr<=0xe93a-2*(n-1)
        captures.append((addr,bytes(u.mem_read(u.reg_read(UC_M68K_REG_A5),n))))
    old=T(sys.argv[1])
    new=T()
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
    for flag,i in product((0,64),range(35)):
        for n in range(128 if i<5 else 4 if i in gauges else 1):
            addr,original=draw(old,i|flag,n)
            if i<5:
                suffix=str(n).encode()
                assert original.endswith(b' '+suffix)
                original=original[:-len(suffix)]+b' '+suffix
            assert draw(new,i|flag,n)==(addr,original)
            count+=1
    print(count,'HUD cases including 5 gun types and damaged items OK')

def contacts(t,levels):
    base=profiles(t)
    def start(kind):
        t.u.mem_write(RAM,base)
        t.u.mem_write(RAM+A,first(levels[2 if kind==28 else 0][1],0x8000+kind))
        for p in (0x800,0x221a,0x243e,0x443c,0x4444):t.write(p,0)
        t.write(A+8,5504)
        t.write(A+12,5504)
    for k in (28,4):
        start(k)
        for dx,dz in ((1,0),(0,1),(1,1)):
            for sign,d in product((-1,1),(319,320,321,384)):
                t.u.reg_write(UC_M68K_REG_A0,RAM+P)
                for i,v in [(0,5504+sign*dx*d),(2,5504+sign*dz*d),(7,0)]:
                    t.u.reg_write(UC_M68K_REG_D7-7+i,v)
                t.run(0xb2ec)
                assert bool(t.u.reg_read(UC_M68K_REG_D7)&65535)==(d<=320)
    for target,r in [(P,320),(A+86,192)]:
        for d in (r,r+1):
            start(28)
            if target!=P:
                t.u.mem_write(RAM+target,first(levels[0][1],0x8004))
                t.write(P+8,800)
                t.write(P+12,800)
            t.write(target+8,5504+15+d)
            t.write(target+12,5504)
            t.write(A+40,256)
            t.write(A+42,4096)
            t.u.reg_write(UC_M68K_REG_A0,RAM+A)
            t.run(0xbd66)
            assert t.rd(A+8)==5504+15*(d>r)
            assert [t.rd(A+i) for i in (44,46,48)]==[128,196,96]
            assert t.rd(P+44)==256
    print('Both directions, both axes, diagonal, other robot and stored widths OK')

if __name__=='__main__':
    with tempfile.TemporaryDirectory() as td:
        prior.RAM8=Path(td)/'8.ram'
        prior.RAM8.write_bytes(read_ram(sys.argv[3]))
        src=Path(sys.argv[1]).read_bytes()
        dst=Path(sys.argv[2]).read_bytes()
        assert build(sys.argv[1],Path(td)/'built').r==dst
        for p,data in edits(src).items():assert dst[p:p+len(data)]==data
        levels={f:(grid,slots) for c,f,grid,slots in floors(src,True) if c==0}
        labels()
        contacts(T(),levels)
        graphics(T(sys.argv[1]),T(),levels)
