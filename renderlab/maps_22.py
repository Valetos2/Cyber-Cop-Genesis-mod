"""21.bin 22.bin 16.bin GS1.ram. Same views as test_20, now strict equality."""
from test_20 import pair,palettes,ramp,Replay,floors
from pathlib import Path
import struct,sys,random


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
            v=pair(a,b,buf,(m,x,z,rng.randrange(512)*2,rng.choice((-75,-32,0,20,68)),16+4*(j%5)),True)
            n+=1
            diff+=int(v>0)
            total+=v
    print(n,'map pairs;',diff,'changed;',total,'changed wall pixels')
    assert n==1024 and diff==0
    for mode in range(4):
        for i,col in enumerate((0,0x5202,0x5232,0x5262,0x5292)):
            for pitch in (-36,-1,0,22):
                buf=bytearray(original)
                if col:buf[0x284c:0x286c]=r[col:col+32]
                buf[0x120]=mode
                pair(a,b,buf,(2+int(pitch not in (-1,0)),0x2c93,0xec6,1008,pitch,24),True)
    print('GS1: 80 pairs, all exact including 64 special-vision comparisons')
if __name__=='__main__':test(*sys.argv[1:])
