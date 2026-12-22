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
from build_28 import LAST,SPAN

def spans():
    # Every on-screen horizontal interval, both fill modes, plus
    # crossing, touching and wholly missing either clipping boundary.
    from random import Random
    machine=T()
    rand=Random(62028)
    n=0
    cases=[(l,r) for l in range(192) for r in range(l,192)]
    cases.extend([(-6000,r) for r in (-50,-1,*range(192),4096)])
    cases.extend([(l,6140) for l in range(195)])
    for dither in (0,0xffff):
        machine.write(0x2690,dither)
        for l,r in cases:
            y=rand.randrange(128)
            bg=rand.randbytes(12288)
            machine.u.mem_write(0xffff0400,rand.randbytes(32))
            def raster(pc):
                machine.u.mem_write(0xffff8934,bg)
                for k,v in ((UC_M68K_REG_D0,l),(UC_M68K_REG_D1,y),
                            (UC_M68K_REG_D2,r),(UC_M68K_REG_A4,0xffff0400)):
                    machine.u.reg_write(k,v&0xffffffff)
                machine.run(pc)
                return machine.u.mem_read(0xffff8934,12288)
            assert raster(0xe074)==raster(SPAN),(dither,l,r,y)
            n+=1
    print(n,'inclusive horizontal spans identical to $E074, solid and patterned')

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
        assert 0<=y<=127 and y not in actual,(l,y,r)
        actual[y]=(l,r)
    t.u.hook_add(UC_HOOK_CODE,row,begin=SPAN,end=SPAN)
    for upper in (False,True):
        radius=64 if upper else 128
        n=rows=0
        worst=0
        for m in (0,1):
            for tilt in (-100,-80,-70,-52,-18,0,20,40,58,80,100):
                t.write(0xf00,m)
                t.write(0xf1a,tilt)
                p=tilt*m
                for z in (72,96,128,150,210,260,314,366,383,384,385,392,451,516,587,702,818,820,960,1081,LAST):
                    for h in ((1,9,24,32,39,48,100,150,180,220,272,312,380,412) if upper else
                              (100,125,150,180,220,260,370,488)):
                        for x in (-123,0,90):
                            color=(7 if x else 9) if upper else 4
                            t.u.mem_write(0xffff533c,struct.pack('>Hhhhh',color,x,z,h,-1))
                            actual.clear()
                            t.run(0xd4a0)
                            n+=1
                            expected={}
                            for y in range(128):
                                k=70+tilt-y
                                if (k>=0 if upper else k<=0):continue
                                depth=h*(65536+p*p-p*k)/(256*abs(k))
                                if abs(depth-z)>radius+1e-10:continue
                                f=abs(k)*256/(h*math.hypot(256,p))
                                w=math.sqrt(max(0,radius**2-(z-depth)**2))
                                expected[y]=(96+(x-w)*f,96+(x+w)*f)
                            assert set(actual)==set(expected),(upper,m,tilt,x,z,h,set(actual)^set(expected))
                            for y,(a,b) in expected.items():
                                l,r=actual[y]
                                e=max(abs(l-a),abs(r-b))
                                assert e<=2,(upper,m,tilt,x,z,h,y,l,r,a,b)
                                worst=max(worst,e)
                            rows+=len(actual)
        print('Ceiling' if upper else 'Floor',n,'camera cases,',rows,'rows, maximum horizontal deviation',round(worst,4),'px')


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
            assert now.rd(ptr) in (4,7,9)
            hits.append((now.rd(ptr+2),now.rd(ptr+4),now.rd(ptr)))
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
                    assert hits and min(abs(z0-d) for x0,z0,col in hits if col==4)<=1,(m,off,d,hits)
                n+=1
    print(n,'GS2 lamp poses,',changed,'changed frames, changes limited to floor light, unchanged depth buffers')

    # Repeat with the lamp, on and off, on an otherwise empty map.
    base=clean(now)
    base[0x856]=0
    n=changed=0
    for flag in (0x82,0xc2):
        base[0x305a+at(40,36)]=flag
        for pitch,h in ((-100,220),(-80,300),(-70,388),(-100,488),(-70,511)):
            for addr,value in ((0x1a8,pitch),(0x1c0,pitch+70),(0x2624,h),(0x441c,h)):
                struct.pack_into('>H',base,addr,value&65535)
            old.ram=now.ram=bytes(base)
            for m in range(4):
                for off in (-85,0,85):
                    for d in (124,228,319,382,480,573,782,LAST,LAST+2):
                        hits.clear()
                        x=40*256+128+off
                        z=36*256+128-d
                        a,b=[scene(t,m,x,z,0) for t in (old,now)]
                        color=9 if flag==0xc2 else 7
                        if 382<=d<=LAST:
                            assert any(c==color and abs(depth-d)<=1 for _,depth,c in hits),(flag,pitch,h,m,d,hits)
                        assert all(c==color for _,_,c in hits)
                        dif=a!=b
                        if np.any(dif):
                            assert hits and all(np.isin(v[dif],[0,color]).all() for v in (a,b)),(flag,pitch,h,m,off,d,hits,np.unique(a[dif]),np.unique(b[dif]))
                            changed+=1
                        assert now.buf()[0x40ce:0x418e]==old.buf()[0x40ce:0x418e]
                        n+=1
    assert changed>0
    print(n,'ceiling poses,',changed,'changed frames, changes limited to the luminaire, unchanged depth buffers')

def footprints():
    # Report base widths without copying graphics into test data.
    from build_19 import catalog
    from statistics import median
    r=Path(sys.argv[2]).read_bytes()
    old=Path(sys.argv[1]).read_bytes()
    tabs=catalog(r)
    assert tabs==catalog(old)
    assert old[0x200000:0x220000]==r[0x200000:0x220000]
    # Check every sampled strip, including its guard. The t27 catalog
    # already points to direct (uncompressed) strips in both cartridges.
    assert all(r[a:a+121]==old[a:a+121] for _,columns in tabs for a in columns)
    print('Family / native frame interval / 8-row support span (min, median, max)')
    for name,i,j,h in [('detector',15,17,27),('pillars',38,41,41),('table',41,42,32),
            ('slime',42,50,16),('capsule',54,57,100),('crab',57,61,98),('hologram',57,60,100),
            ('1C',62,76,98),('human',76,116,80),('projector',116,124,32),
            ('crate',125,133,28),('pillar',134,135,41),('red',135,165,98),
            ('plant',165,174,45),('pole',174,175,120),('chair',175,184,58),
            ('barrel',184,187,42),('tracks',195,203,81),('large robot feet',226,250,73),
            ('Mission robot',253,283,98),('Mission barrel',283,284,42),
            ('seat',284,285,19),('seat',286,287,19)]:
        widths=[]
        for k in range(i,j):
            # Recover a boolean support mask, keeping both packed pixels.
            a=np.array([list(r[p:p+h]) for p in tabs[k][1]],dtype=np.uint8)
            pairs=np.stack((a>>4,a&15),axis=1).reshape(len(a)*2,h)
            xx,yy=np.where(pairs)
            widths.append(int(np.ptp(xx[yy>=yy.max()-7]))+1)
        print(name,i,j-1,min(widths),median(widths),max(widths))
    print('All',len(tabs),'frame pointer sets unchanged')

def actors(t):
    a=0x4468
    types={}
    for p in (0x4038,0x4144,0x41ce,0x4250,0x432e,0x4438,0x1f0d4a):
        t.write(0x7c98,0xffff7ca0,4)
        t.write(0x7c9c,0xffff4468,4)
        t.u.mem_write(0xffff4468,bytes(86))
        t.run(p)
        types[t.rd(a+2)&255]=t.buf()[a:a+86]
    ram=prior.RAM8.read_bytes()
    for b in range(a,0x4f7e,86):
        if ram[b+2]&128:types.setdefault(ram[b+3],ram[b:b+86])
    assert len(types)==9
    return types

def walk():
    old,now=[T(f) for f in sys.argv[1:3]]
    t=now
    base=clean(t)
    a=0x4468
    types=actors(t)
    phase=None
    def select(machine):
        # Freeze the specified drawing pose after animation, for both ROMs.
        def hook(u,*_):
            b=u.reg_read(UC_M68K_REG_A0)&65535
            if phase is not None and (b==a or machine.rd(b+2)==27):
                machine.write(b+(34 if code in (4,6) else 32),phase)
        machine.u.hook_add(UC_HOOK_CODE,hook,begin=0x3bf97c,end=0x3bf97c)
    for t in (old,now):select(t)
    def frame(t,code,d,h=180,up=0,wall=False):
        data=bytearray(base)
        for loc,val in [(0x2624,h),(0x441c,h),(0x800,int(code in (0x9c,0x9d,0x9e)))]:
            struct.pack_into('>H',data,loc,val)
        if code>=128:
            data[0x305a+at(40,36)]=code
        elif code:
            data[a:a+86]=types[code]
            for off,v in [(8,40*256+128),(12,36*256+128),
                          (10,struct.unpack_from('>H',types[code],10)[0]+up)]:
                struct.pack_into('>H',data,a+off,v)
            struct.pack_into('>I',data,a+58,0xbd5e)
        if wall:
            for x in range(34,47):data[0x305a+at(x,33)]=0x81
        t.ram=bytes(data)
        return scene(t,0,int(40.5*256),int((36.5-d)*256),0,32)
    n=0
    for code in (0x8a,0x8f,0x93,0x94,0x95,0x96,0x97,0x99,0x9a,0x9c,0x9d,0x9e,
                 0x9f,0xa0,0xa1,0xa3,*range(0xa5,0xc0)):
        for d in (3,4,5,6,7,8,10,12,14,15):
            blank=frame(now,0,d)
            x=frame(now,code,d)
            assert np.array_equal(x,frame(old,code,d))
            delta=np.where(x!=blank)[0]
            assert len(delta) and abs(int(delta.max())-57-180//d)<=1,(code,d,delta)
            n+=1
    print(n,'prop and pickup checks identical to t27')
    n=0
    for code in types:
        for d in (3,4,5,6,7,8,10,12,16,17,22,25,30,31,31.85):
            for wall in ([False,True] if d>=17 else [False]):
                blank=frame(now,0,d,wall=wall)
                ref=frame(old,code,d,wall=wall)
                pic=frame(now,code,d,wall=wall)
                if code not in (26,27) or d>=10:assert np.array_equal(ref,pic),(code,d)
                yy=np.where(pic!=blank)[0]
                assert bool(len(yy))!=wall,(code,d)
                if wall:assert now.rd(0x23b2)==0
                elif code!=16:
                    offset=2 if code==6 else correction(code,180,now.rd(a))
                    assert abs(yy.max()-(57+int(180//d)+offset))<=1,(code,d,yy.max())
                for k in (0,8,10,12,14,18,20,22,24,44,46):
                    assert old.rd(a+k)==now.rd(a+k)
                n+=1
    print(n,'enemy checks, nine types, R32, walls and world coordinates')
    for code in (26,27,6):
        assert np.array_equal(frame(old,code,4,up=24),frame(now,code,4,up=24))
    n=seen=0
    holo={}
    for code,lo,hi in [(0x91,57,60),(27,57,61),(26,135,165),(6,226,250),
                       (28,62,76),(25,76,116),(29,253,283),(4,195,203),(20,42,50)]:
        for d in (3.5,4,5,6,8,10,12):
            distance=d+2*(code==0x91)
            blank=frame(now,0,distance)
            for phase in range(lo,hi):
                b=0x6c22 if code==0x91 else a
                ref=frame(old,code,distance)
                pic=frame(now,code,distance)
                assert now.rd(b+(34 if code in (4,6) else 32))==phase
                shift=(old.rd(b+16)-now.rd(b+16)+32768)%65536-32768
                if code==0x91:
                    assert abs(shift)<=6
                else:
                    assert shift==correction(code,180,now.rd(b)),(code,d,phase,shift)
                if code not in (26,27,0x91):assert np.array_equal(ref,pic)
                yy=np.where(pic!=blank)[0]
                if len(yy):
                    seen+=1
                    if code==0x91:holo[d,phase]=yy.max()
                    if code==27 and phase<=59:assert holo[d,phase]==yy.max()
                    if code in (26,27,0x91):
                        delta=int(yy.max())-(57+int(180//d)+correction(code,180,now.rd(b)))
                        assert abs(delta)<=2,(code,d,phase,delta)
                n+=1
    assert len(holo)==21 and seen==n
    print(n,'forced pose/scale pairs,',seen,'visible, 21 matching crab/hologram baselines')
    phase=None
    for code in (26,27):
        for h in (125,150,180,240,360,470):
            for d in (2,3,4,6,8,12,16):
                frame(old,code,d,h)
                frame(now,code,d,h)
                assert old.rd(a+16)-now.rd(a+16)==correction(code,h,now.rd(a))
    print('84 camera height checks and lift-off exclusions OK')

def correction(code,h,z):
    if code not in (26,27,0x91):return 0
    factor=9/16 if code==26 else 1
    return min(2,int(0.5+2*factor*(1024/z)**2*h/180))


def continuity():
    for path in (test_27.one,test_27.two,prior.RAM8):
        ts=[T(f,path) for f in sys.argv[1:3]]
        def check(mode,*args):
            a,b=[scene(t,mode,*args) for t in ts]
            assert ts[0].buf()[0x40ce:0x418e]==ts[1].buf()[0x40ce:0x418e]
            assert ts[0].rd(0x4fd4,4)==ts[1].rd(0x4fd4,4)
            if path==test_27.one:assert np.array_equal(a,b)
            elif path==test_27.two:
                assert all(np.isin(v[a!=b],[0,4]).all() for v in (a,b))
        for mode in range(4):check(mode)
        if path==prior.RAM8:
            for z in range(17,41):
                for yaw in (0,512):
                    for mode in (0,2):check(mode,7296,z*256+128,yaw)
    print('GS1 identical, GS2 only floor colors, GS8 corridor both ways. Queue sizes and depth OK')

def queue():
    # Project an isolated lamp in front of the camera. Cover the shared
    # tail between the light list and the wall pointer, in both modes.
    t=T()
    for x,v in ((0x260c,0),(0x2622,4096),(0x2624,180),(0x2626,4096),(0xf1a,58)):
        t.write(x,v)
    for pitch in (-100,0,58,100):
        t.write(0xf1a,pitch)
        for count in (0,98,99,100):
            for flag in (0,64):
                for depth in (330,460,1024,LAST+1,LAST+2,1700):
                    for off in (0,81,-81):
                        for enabled in (0,1):
                            t.write(0x856,0 if enabled else 255,1)
                            p=0xffff533c+10*count
                            t.write(0x5338,p,4)
                            t.write(0x5724,0xffff5ace,4)
                            t.write(0x6bcc+8,4096+off-128)
                            t.write(0x6bcc+12,4096+depth-128)
                            t.u.reg_write(UC_M68K_REG_D0,flag)
                            t.u.reg_write(UC_M68K_REG_A0,0xffff6bcc)
                            t.run(0xcfc8)
                            end=t.rd(0x5338,4)
                            assert t.rd(0x5724,4)==0xffff5ace
                            assert p<=end<=0xffff5724 and (end-p)%10==0
                            if not enabled:assert p==end
                            for q in range(p&65535,end&65535,10):
                                if t.rd(q)==4:
                                    assert flag==0
                                    assert (t.rd(q+8)==65535)==(depth-1<=LAST)
                                    if depth-1<=LAST:
                                        x=t.rd(q+2)
                                        assert abs(((x+32768)%65536-32768)-off)<=1,(off,x,depth,t.rd(q+4),q,count,t.rd(0x260c))
                                        assert t.rd(q+4)==depth-1
                                else:
                                    assert t.rd(q)==(9 if flag else 7)
                                    assert (t.rd(q+8)==65535)==(depth-1<=LAST)
    print('1152 queue checks, both lamp types, lights off, last slots and depth switch OK')


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as td:
        prior.RAM8,test_27.one,test_27.two=[Path(td)/name for name in ('8.ram','1.ram','2.ram')]
        for p,arg in zip((prior.RAM8,test_27.one,test_27.two),sys.argv[3:6]):
            p.write_bytes(read_ram(arg))
        for test in sys.argv[6:] or ['spans','disk','lamps','queue','continuity','footprints','walk','psy','jump']:
            globals()[test]()

