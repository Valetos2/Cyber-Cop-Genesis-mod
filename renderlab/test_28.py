"""38t28 offline. Supply t27.bin t28.bin t22.gs8 t26.gs1 t26.gs2."""
from pathlib import Path
import math
import sys
import struct
import tempfile
import numpy as np
from unicorn import UC_HOOK_CODE
from unicorn.m68k_const import (UC_M68K_REG_D0,UC_M68K_REG_D1,UC_M68K_REG_D2,
                                UC_M68K_REG_A0,UC_M68K_REG_A4)
from test_24 import T,scene,read_ram,at,prior,clean,psy,jump
import test_27
from build_28 import LAST

def disk():
    # Ignore rasterizer nibble conventions here. Compare its actual
    # input spans with a double precision inverse camera transformation.
    t=T()
    t.u.reg_write(UC_M68K_REG_A0,0xffff533c)
    t.u.reg_write(UC_M68K_REG_A4,0xffff0400)
    actual={}
    def row(u,*_):
        l,y,r=[(u.reg_read(k)+32768)%65536-32768 for k in
               (UC_M68K_REG_D0,UC_M68K_REG_D1,UC_M68K_REG_D2)]
        assert 0<=y<=127 and y not in actual
        actual[y]=(l,r)
    t.u.hook_add(UC_HOOK_CODE,row,begin=0xe074,end=0xe074)
    n=rows=0
    worst=0
    for m in (0,1):
        for tilt in (-70,-52,-18,0,20,40,58):
            t.write(0xf00,m)
            t.write(0xf1a,tilt)
            p=tilt*m
            for z in (128,150,210,260,314,366,383,384,385,392,451,516,587,702,818,820,960,1081,LAST):
                for h in (100,125,150,180,220,260,370,488):
                    for x in (-123,0,90):
                        t.u.mem_write(0xffff533c,struct.pack('>Hhhhh',4,x,z,h,-1))
                        actual.clear()
                        t.run(0xd4a0)
                        n+=1
                        expected={}
                        for y in range(70+tilt):
                            k=70+tilt-y
                            depth=h*(65536+p*p-p*k)/(256*k)
                            if abs(depth-z)>128+1e-10:continue
                            f=k*256/(h*math.hypot(256,p))
                            w=math.sqrt(max(0,128**2-(z-depth)**2))
                            expected[y]=(96+(x-w)*f,96+(x+w)*f)
                        assert set(actual)==set(expected),(m,tilt,x,z,h,set(actual)^set(expected))
                        for y,(a,b) in expected.items():
                            l,r=actual[y]
                            e=max(abs(l-a),abs(r-b))
                            assert e<=2,(m,tilt,x,z,h,y,l,r,a,b)
                            worst=max(worst,e)
                        rows+=len(actual)
    print(n,'camera cases,',rows,'rows, maximum horizontal deviation',round(worst,4),'px')

def lamps():
    old,now=[T(f,test_27.two) for f in sys.argv[1:3]]
    for t in (old,now):
        base=bytearray(t.ram)
        base[0x305a+at(57,26)]=0
        t.ram=bytes(base)
    hits=[]
    def record(u,pc,*_):
        ptr=u.reg_read(UC_M68K_REG_A0)&65535
        if now.rd(ptr+8)==65535:
            assert now.rd(ptr)==4
            hits.append((now.rd(ptr+2),now.rd(ptr+4)))
    now.u.hook_add(UC_HOOK_CODE,record,begin=0xd4a0,end=0xd4a0)
    n=changed=0
    for m in range(4):
        for off in (-96,0,96):
            for d in (280,319,320,350,380,383,384,385,390,*range(396,LAST+90,12),LAST+1,1400):
                hits.clear()
                x=56*256+128-d
                z=26*256+128+off
                a,b=[scene(t,m,x,z,256) for t in (old,now)]
                dif=a!=b
                if np.any(dif):
                    assert hits and all(np.isin(v[dif],[0,4]).all() for v in (a,b)),(m,off,d,hits,np.unique(a[dif]),np.unique(b[dif]))
                    changed+=1
                assert now.rd(0x5338,4)<=0xffff5724
                assert now.buf()[0x40ce:0x418e]==old.buf()[0x40ce:0x418e]
                if d>=320 and d<=LAST:
                    assert hits and min(abs(z0-d) for x0,z0 in hits)<=1,(m,off,d,hits)
                n+=1
    print(n,'GS2 lamp poses,',changed,'changed frames, changes limited to floor light, unchanged depth buffers')

if __name__=='__main__':
    with tempfile.TemporaryDirectory() as td:
        prior.RAM8,test_27.one,test_27.two=[Path(td)/name for name in ('8.ram','1.ram','2.ram')]
        for p,arg in zip((prior.RAM8,test_27.one,test_27.two),sys.argv[3:6]):
            p.write_bytes(read_ram(arg))
        for test in sys.argv[6:] or ['disk','lamps']:
            globals()[test]()

