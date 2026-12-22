"""test_31.py original.bin 30.bin 31.bin lift.ram 29.gs0 29.gs1"""
import math, sys, struct, tempfile, hashlib
from pathlib import Path
import numpy as np
from test_24 import T,read_ram,scene
from check_seams import pixels
from unicorn.m68k_const import UC_M68K_REG_D0
from build_31 import field,open_air,BASE
from visibility_16 import floors
orig,old,new,lift,gs0,gs1=map(Path,sys.argv[1:7])

def repair():
    n=0
    for rom in (old,new):
        t=T(rom,lift)
        t.u.mem_write(0x6eda,b'\x4e\x75')
        for k in (0,1,6,16,31,32,33,49,51):
            for item in (0,4,6,12,18,19,20,21,22,25,29):
                for prev in (None,0,max(0,k-1),min(51,k+1)):
                    inv=[255]*52
                    inv[(k+3)%52]=30
                    if prev is not None:inv[prev]=item
                    inv[k]=item|64
                    t.inventory(*inv)
                    t.write(0x2740,k)
                    t.write(0x21ba,item|64)
                    t.write(0x214c,31)
                    t.write(0x2a22,15,1)
                    t.write(0x202e,0x7192,4)
                    t.run(0x7192)
                    inv[k]=item
                    assert bytes(inv)==t.buf()[0x2f50:0x2f84]
                    assert not t.rd(0x214c) and not t.rd(0x202e,4)
                    if rom==new:
                        assert (t.rd(0x2740),t.rd(0x21ba))==(inv.index(item),item)
                        n+=1
        for items in [(18,82,20),(82,82,20),(20,82,18),(20,84,18)]:
            t.inventory(*items)
            t.write(0x2740,1)
            t.write(0x21ba,items[1])
            t.write(0x214c,31)
            t.write(0x2a22,15,1)
            t.run(0x7192)
            print(rom.name,items,'slot',t.rd(0x2740),'selection',t.rd(0x21ba))
        for value in (0,29,30,31):
            t.inventory(18,82,20)
            t.write(0x2740,1)
            t.write(0x21ba,82)
            t.write(0x214c,value)
            t.write(0x2a22,253,1) # -3, force unsuccessful roll
            t.run(0x7192)
            assert t.rd(0x2f51,1)==82 and t.rd(0x2740)==1 and t.rd(0x21ba)==82
    print(n,'successful repair selections and failed/pending rolls OK')

def panel(rom,k,access=7,button=4,c=0,mouse=0):
    t=T(rom,lift)
    t.write(0x26b8,0x8d42,4)
    t.write(0x270f,255,1) # disable saving in this test
    t.write(0x800,c)
    t.write(0x26bc,access*32)
    t.write(0x270a,255,1)
    t.write(0x270e,0,1)
    t.write(0x200,mouse)
    t.u.reg_write(UC_M68K_REG_D0,button)
    t.run(0x8e74)
    accepted=t.rd(0x7dca)==177
    out=[]
    for held in [0,k,k,0]:
        t.run(0x8d9c)
        t.write(6,t.rd(4))
        t.write(4,255-held)
        t.u.reg_write(UC_M68K_REG_D0,255-held)
        t.run(0x5370)
        out.append((t.rd(0x202a,4),t.rd(0x29ce)-128,t.rd(0x29c8)-128))
    return accepted,out

def lifts():
    assert hashlib.sha256(orig.read_bytes()).hexdigest()=='98838ed8d69349ab64a99e4a4e0ea72843d47b175b69fda36957283932f0aba9'
    for k,target in [(4,200),(8,240)]:
        for rom,expect in [(orig,[216,target,target,216]),(old,[216,target,216,216]),(new,[216]*4)]:
            a,r=panel(rom,k)
            assert a and [v[1] for v in r]==expect
            print(rom.name,k,expect)
        assert panel(old,k,mouse=1)==panel(new,k,mouse=1)
    for c in (0,1):
        for button in range(0,28,2):
            for k in (1,2,4,8,16,128):
                a,r=panel(new,k,7,button,c)
                assert a and r==[(0x56a8,216,160)]*4,(c,button,k,a,r)
            if button:
                for k in (1,2,4,8):
                    a,r=panel(new,k,0,button,c)
                    assert not a and (a,r)==panel(old,k,0,button,c)
    print('Lift tests, accepted/denied, both campaigns OK')

def coords(yaw,p,mode):
    stars={}
    for row in field():
        for az,height,color in row:
            delta=(az-yaw+512)%1024-512
            if abs(delta)>=96:continue
            angle=delta*math.tau/1024
            x=round(256*math.tan(angle))
            h=(height*round(256/math.cos(angle))+128)//256
            y=h+p
            if p and mode&1:
                k=(p*h+32)//64
                scale=round(16384*65536/(65536-k*64))
                y=(scale*y+8192)//16384
                x=((scale*round(math.hypot(256,p))//256)*x+8192)//16384
            x+=96
            y=54-y
            if 0<=x<192 and 0<=y<128:stars.setdefault((y,x),color)
    return stars

def sky(ram):
    t=T(new,ram)
    address=0xffff8934
    blank=bytes(12288)
    t.write(0x4fd4,0xffff4fd8,4)
    def draw():
        t.u.mem_write(address,blank)
        t.run(0xcf72)
        return bytes(t.u.mem_read(address,12288))
    t.write(0xf94,738)
    t.write(0xf1a,0)
    t.write(0xf00,2)
    t.write(0xf96,0x330b)
    plain=draw()
    assert plain!=blank
    for c,f,g in floors(old.read_bytes()):
        t.write(0x800,c)
        t.write(0x2606,f)
        t.write(0xf96,0x330b)
        if f!=6:
            assert draw()==blank
            continue
        mask=open_air(g)
        for i in range(4000):
            x,z=i%80,49-i//80
            t.write(0xf96,x*256+z)
            expected=plain if mask[i//8]&(1<<(i%8)) else blank
            assert draw()==expected,(c,x,z)
        print('Parking mask checked',c)
    t.write(0x2606,6)
    t.write(0x800,0)
    t.write(0xf96,0x330b)
    t.write(0x26c,0x102)
    assert draw()==blank
    t.write(0x26c,0)
    n=0
    for m in (2,3):
        t.write(0xf00,m)
        for p in (-128,-100,-57,-40,-39,-1,0,1,20,41,42,100):
            t.write(0xf1a,p)
            for yaw in range(0,1024,2 if p in (-100,0) else 26):
                t.write(0xf94,yaw)
                pix=pixels(draw())
                found={q:int(pix[q]) for q in zip(*np.where(pix))}
                target=coords(yaw,p,m)
                assert found==target,(m,p,yaw,set(found.items())^set(target.items()))
                n+=1
    print('Projection',n,'views OK')
    t.write(0xf1a,0)
    t.write(0xf94,738)
    for v in (0x15,0x10,0x01,0xff):
        t.u.mem_write(address,bytes([v])*12288)
        t.run(0xcf72)
        oldpix=pixels(bytes([v])*12288)
        assert np.array_equal(pixels(t.buf()[0x8934:0xb934]),np.where(oldpix,oldpix,pixels(plain)))
    print('Nibble occlusion OK')

def views(ram):
    a,b=T(old,ram),T(new,ram)
    count=0
    for m in range(4):
        for p in [-100,-20,0,40,95]:
            for y in [0,256,512,738,1022]:
                for t in (a,b):
                    r=bytearray(t.ram)
                    struct.pack_into('>h',r,0x1a8,p)
                    struct.pack_into('>h',r,0x1c0,p+70)
                    t.ram=bytes(r)
                pa,pb=[scene(t,m,yaw=y).copy() for t in (a,b)]
                for lo,hi in [(0x40ce,0x418e),(0x23b2,0x2454),(0x2d40,0x2f40)]:
                    assert a.buf()[lo:hi]==b.buf()[lo:hi]
                if b.rd(0x2606)==6:
                    assert b.rd(0xf94)==y
                    for q,ink in coords(y,p,m).items():
                        if pa[q]==0:pa[q]=ink
                assert np.array_equal(pa,pb),(m,p,y)
                count+=1
    print('Matched full render passes',count,ram.name)

if __name__=='__main__':
    assert hashlib.sha256(old.read_bytes()).hexdigest()==BASE
    repair()
    lifts()
    with tempfile.TemporaryDirectory() as td:
        for k,path in enumerate((gs0,gs1)):
            dst=Path(td)/('gs%d.ram'%k)
            dst.write_bytes(read_ram(path))
            if not k:sky(dst)
            views(dst)
