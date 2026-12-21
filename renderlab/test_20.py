"""38t20: 19.bin 20.bin 16.bin private-64k.ram. No extracted data in git."""
from pathlib import Path
import struct,sys,random
import numpy as np
from visibility_16 import floors
from test_14 import draw
from probe import Replay
from unicorn.m68k_const import UC_M68K_REG_D7,UC_M68K_REG_A7,UC_M68K_REG_PC

def palettes(rom):
    return [rom[x:x+32] for p in (0x10b8c,0x22850c) for x in struct.unpack_from('>16I',rom,p)]

def shade(s,z):
    s.u.reg_write(UC_M68K_REG_D7,z)
    s.u.reg_write(UC_M68K_REG_A7,0xfffffe00)
    s.u.emu_start(0xf618c,0xe4d0,count=60)
    assert s.u.reg_read(UC_M68K_REG_PC)==0xe4d0
    return s.rd(0x2690)

def ramp(s,r,p):
    s.u.mem_write(0xffff0000,s.ram)
    s.u.mem_write(0xffff284c,p)
    s.write(0x107,0,1)
    pal=np.frombuffer(p,'>u2').astype('int32')
    y=sum((pal>>k)&14 for k in (0,4,8))
    def brightness(w):
        a,b=divmod(w,16)
        return y[a]+y[b]
    lut=brightness(np.arange(256))
    indices=[]
    for d in range(65):
        value=shade(s,d*128)
        assert 0x82<=value>>8<=0x87 and 29<=value%256<102
        indices.append(value%256)
    for z in [0x2080,0x7fff,0x8000,0xffff]:
        assert shade(s,z)%256==indices[-1]
    result=[]
    for mode in range(4):
        t=np.frombuffer(r,'uint8',offset=0x1e0000+mode*16384,count=16384).reshape(256,64)
        ramps=[]
        for ids in ([min(j,28) for j in range(65)],indices):
            tiles=t[ids]
            assert np.all(tiles[:,:32]==tiles[:,32:])
            assert all(1<=n<=6 for n in np.unique(np.concatenate((tiles>>4,tiles&15))))
            ys=lut[tiles].sum(axis=1)
            assert all(np.diff(ys)<=0)
            ramps.append(len(set(ys)))
        assert ramps[1]>ramps[0],ramps
        result.append(tuple(ramps))
    return result

def pair(old,new,buf,args,same=False):
    old.ram=new.ram=bytes(buf)
    a,b=(np.frombuffer(draw(q,*args),'uint8') for q in (old,new))
    for pos,n in [(0x23b2,160),(0x2d40,512),(0x40ce,192),(0x4fd4,532),(0x284c,32)]:
        assert old.u.mem_read(0xffff0000+pos,n)==new.u.mem_read(0xffff0000+pos,n),(hex(pos),args)
    if same:
        assert np.array_equal(a,b),args
        return 0
    count=0
    for bit in (4,0):
        i,j=(a>>bit)&15,(b>>bit)&15
        diff=i!=j
        assert np.all((i[diff]>=2)&(i[diff]<=7)) and np.all((j[diff]>=1)&(j[diff]<=7)),args
        count+=np.count_nonzero(diff)
    return count

def test(before,after,maps,ram):
    a,b=Replay(before,ram),Replay(after,ram)
    original=a.ram
    r=Path(after).read_bytes()
    pal=palettes(r)
    for p in sorted(set(pal)):
        print(p[4:14].hex(),ramp(b,r,p))
    rng=random.Random(20)
    n=diff=total=0
    for c,f,grid in floors(Path(maps).read_bytes()):
        buf=bytearray(original)
        buf[0x1ba0:0x1ba2]=b'\xff\xff'
        buf[0x26c:0x26e]=bytes(2)
        struct.pack_into('>H',buf,0x800,c)
        struct.pack_into('>H',buf,0x2606,f)
        buf[0x305a:0x305a+4000]=bytes(k if k==129 else 0 for k in grid)
        buf[0x284c:0x286c]=pal[c*16+f]
        clear=[a for a,t in enumerate(grid) if t!=129 and 0<a//80<49 and 0<a%80<79]
        for j in range(32):
            k=rng.choice(clear)
            x,z=k%80*256+rng.randrange(1,256),(49-k//80)*256+rng.randrange(1,256)
            buf[0x120]=j%4
            buf[0x107]=255 if j>=24 else 0
            buf[0x108]=255 if j&8 else 0
            buf[0xf16]=255 if j&16 else 0
            m=2+(j//4%2)
            v=pair(a,b,buf,(m,x,z,rng.randrange(512)*2,rng.choice((-75,-32,0,20,68)),16+4*(j%5)),j>=24)
            n+=1
            diff+=int(v>0)
            total+=v
    print(n,'map pairs;',diff,'changed;',total,'changed wall pixels')
    assert diff>250
    for mode in range(4):
        for i,col in enumerate((0,0x5202,0x5232,0x5262,0x5292)):
            for pitch in (-36,-1,0,22):
                buf=bytearray(original)
                if col:buf[0x284c:0x286c]=r[col:col+32]
                buf[0x120]=mode
                pair(a,b,buf,(2+int(pitch not in (-1,0)),0x2c93,0xec6,1008,pitch,24),bool(col))
    print('GS1: 80 pairs, including 64 exact special-vision comparisons')
if __name__=='__main__':test(*sys.argv[1:])
